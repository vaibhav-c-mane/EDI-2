from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.constants import PatientStatus, PriorityLevel, RequiredBedType, Severity
from app.database import get_db
from app.models import Patient
from app.schemas.patient import (
    PatientCreate, PatientDetailOut, PatientOut, PatientUpdate, PriorityInput, PriorityResult,
)
from app.services import patient_service
from app.services.common import get_or_404
from app.services.priority import calculate_priority

router = APIRouter(prefix="/api/patients", tags=["Patients"])


@router.get("", response_model=list[PatientOut])
def list_patients(
    search: Optional[str] = None,
    hospital_id: Optional[int] = None,
    priority_level: Optional[PriorityLevel] = None,
    severity: Optional[Severity] = None,
    status: Optional[PatientStatus] = None,
    required_bed_type: Optional[RequiredBedType] = None,
    is_emergency: Optional[bool] = None,
    sort_by: Literal["priority_score", "age", "waiting_time_minutes", "created_at", "full_name"] = "priority_score",
    sort_order: Literal["asc", "desc"] = "desc",
    limit: int = Query(default=500, ge=1, le=2000),
    db: Session = Depends(get_db),
):
    patients = patient_service.list_patients(
        db, search, hospital_id, priority_level, severity, status, required_bed_type,
        is_emergency, sort_by, sort_order, limit,
    )
    return [PatientOut.model_validate(p) for p in patients]


@router.post("/priority-preview", response_model=PriorityResult)
def priority_preview(payload: PriorityInput):
    """Compute a priority score WITHOUT saving (used for the live preview in the form)."""
    result = calculate_priority(**payload.model_dump())
    return PriorityResult(score=result.score, level=result.level, reasons=result.reasons)


@router.post("/recalculate-priorities")
def recalculate_priorities(db: Session = Depends(get_db)):
    count = patient_service.recalculate_all_priorities(db)
    return {"message": f"Recalculated priority for {count} patients."}


@router.get("/{patient_id}", response_model=PatientDetailOut)
def get_patient(patient_id: int, db: Session = Depends(get_db)):
    return PatientDetailOut.model_validate(get_or_404(db, Patient, patient_id, "Patient"))


@router.post("", response_model=PatientOut, status_code=201)
def create_patient(payload: PatientCreate, db: Session = Depends(get_db)):
    patient = patient_service.create_patient(db, payload.model_dump())
    return PatientOut.model_validate(patient)


@router.put("/{patient_id}", response_model=PatientOut)
def update_patient(patient_id: int, payload: PatientUpdate, db: Session = Depends(get_db)):
    patient = patient_service.update_patient(db, patient_id, payload.model_dump(exclude_unset=True))
    db.refresh(patient)
    return PatientOut.model_validate(patient)


@router.post("/{patient_id}/discharge", response_model=PatientOut)
def discharge_patient(patient_id: int, db: Session = Depends(get_db)):
    patient = patient_service.discharge_patient(db, patient_id)
    db.refresh(patient)
    return PatientOut.model_validate(patient)
