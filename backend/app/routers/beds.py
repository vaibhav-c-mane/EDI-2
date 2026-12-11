from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.constants import BedStatus, BedType
from app.database import get_db
from app.models import Bed, BedAllocationLog
from app.schemas.bed import BedAllocateIn, BedCreate, BedLogOut, BedOut, BedReleaseIn, BedStatusIn
from app.schemas.patient import PatientOut
from app.services import bed_service

router = APIRouter(prefix="/api/beds", tags=["Beds"])


@router.get("", response_model=list[BedOut])
def list_beds(hospital_id: Optional[int] = None, bed_type: Optional[BedType] = None,
              status: Optional[BedStatus] = None, db: Session = Depends(get_db)):
    stmt = select(Bed).order_by(Bed.hospital_id, Bed.bed_type, Bed.bed_number)
    if hospital_id is not None:
        stmt = stmt.where(Bed.hospital_id == hospital_id)
    if bed_type:
        stmt = stmt.where(Bed.bed_type == bed_type)
    if status:
        stmt = stmt.where(Bed.status == status)
    return [BedOut.model_validate(b) for b in db.scalars(stmt)]


@router.get("/suggestions")
def live_suggestions(hospital_id: Optional[int] = None, limit: int = Query(default=20, ge=1, le=200),
                     db: Session = Depends(get_db)):
    """Who should get the next bed, worked out fresh from current priorities and free beds."""
    from app.services.suggestion_service import live_suggestions as build
    return build(db, hospital_id=hospital_id, limit=limit)


@router.get("/history", response_model=list[BedLogOut])
def bed_history(limit: int = Query(default=200, ge=1, le=2000), db: Session = Depends(get_db)):
    logs = db.scalars(select(BedAllocationLog).order_by(BedAllocationLog.performed_at.desc()).limit(limit))
    return [BedLogOut(
        id=l.id, bed_id=l.bed_id, bed_number=l.bed.bed_number, bed_type=l.bed.bed_type,
        patient_id=l.patient_id, patient_name=l.patient.full_name, hospital_id=l.hospital_id,
        hospital_name=l.hospital.name, action=l.action, notes=l.notes, performed_at=l.performed_at,
    ) for l in logs]


@router.post("", response_model=BedOut, status_code=201)
def create_bed(payload: BedCreate, db: Session = Depends(get_db)):
    bed = bed_service.create_bed(db, payload.hospital_id, payload.bed_number, payload.bed_type, payload.ward)
    return BedOut.model_validate(bed)


@router.get("/{bed_id}/eligible-patients", response_model=list[PatientOut])
def eligible_patients(bed_id: int, db: Session = Depends(get_db)):
    """Patients at the same hospital who need this bed type and don't hold a bed."""
    return [PatientOut.model_validate(p) for p in bed_service.eligible_patients_for_bed(db, bed_id)]


@router.post("/{bed_id}/allocate", response_model=BedOut)
def allocate_bed(bed_id: int, payload: BedAllocateIn, db: Session = Depends(get_db)):
    bed = bed_service.allocate_bed(db, bed_id, payload.patient_id, payload.notes)
    db.refresh(bed)
    return BedOut.model_validate(bed)


@router.post("/{bed_id}/release", response_model=BedOut)
def release_bed(bed_id: int, payload: BedReleaseIn, db: Session = Depends(get_db)):
    bed = bed_service.release_bed(db, bed_id, payload.discharge_patient, payload.notes)
    return BedOut.model_validate(bed)


@router.patch("/{bed_id}/status", response_model=BedOut)
def set_bed_status(bed_id: int, payload: BedStatusIn, db: Session = Depends(get_db)):
    return BedOut.model_validate(bed_service.set_bed_status(db, bed_id, payload.status))
