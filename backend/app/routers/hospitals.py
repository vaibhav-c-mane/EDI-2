from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.exceptions import ServiceError
from app.models import Ambulance, Bed, Doctor, Hospital, Nurse, Patient, Resource
from app.schemas.ambulance import AmbulanceOut
from app.schemas.bed import BedOut
from app.schemas.hospital import HospitalCreate, HospitalOut, HospitalUpdate
from app.schemas.patient import PatientOut
from app.schemas.resource import ResourceOut
from app.schemas.staff import DoctorOut, NurseOut
from app.services.capacity import compute_capacity
from app.services.common import commit_with_alert_sync, get_or_404

router = APIRouter(prefix="/api/hospitals", tags=["Hospitals"])


def _check_unique_name(db: Session, name: str, exclude_id: int | None = None) -> None:
    stmt = select(Hospital).where(Hospital.name == name)
    existing = db.scalar(stmt)
    if existing and existing.id != exclude_id:
        raise ServiceError(409, f"A hospital named '{name}' already exists.")


@router.get("", response_model=list[HospitalOut])
def list_hospitals(db: Session = Depends(get_db)):
    return [HospitalOut.model_validate(h) for h in db.scalars(select(Hospital).order_by(Hospital.id))]


@router.get("/capacity")
def hospitals_capacity(db: Session = Depends(get_db)):
    """Live capacity metrics for every hospital."""
    return list(compute_capacity(db).values())


@router.get("/{hospital_id}", response_model=HospitalOut)
def get_hospital(hospital_id: int, db: Session = Depends(get_db)):
    return HospitalOut.model_validate(get_or_404(db, Hospital, hospital_id, "Hospital"))


@router.post("", response_model=HospitalOut, status_code=201)
def create_hospital(payload: HospitalCreate, db: Session = Depends(get_db)):
    _check_unique_name(db, payload.name)
    hospital = Hospital(**payload.model_dump())
    db.add(hospital)
    commit_with_alert_sync(db)
    return HospitalOut.model_validate(hospital)


@router.put("/{hospital_id}", response_model=HospitalOut)
def update_hospital(hospital_id: int, payload: HospitalUpdate, db: Session = Depends(get_db)):
    hospital = get_or_404(db, Hospital, hospital_id, "Hospital")
    changes = payload.model_dump(exclude_unset=True)
    if "name" in changes:
        _check_unique_name(db, changes["name"], exclude_id=hospital_id)
    for key, value in changes.items():
        setattr(hospital, key, value)
    db.commit()
    return HospitalOut.model_validate(hospital)


@router.get("/{hospital_id}/overview")
def hospital_overview(hospital_id: int, db: Session = Depends(get_db)):
    """Everything about one hospital: capacity, patients, beds, staff, ambulances, resources."""
    hospital = get_or_404(db, Hospital, hospital_id, "Hospital")

    def rows(model, order):
        return db.scalars(select(model).where(model.hospital_id == hospital_id).order_by(order)).all()

    return {
        "hospital": HospitalOut.model_validate(hospital),
        "capacity": compute_capacity(db)[hospital_id],
        "patients": [PatientOut.model_validate(p) for p in rows(Patient, Patient.priority_score.desc())
                     if p.status != "Discharged"],
        "beds": [BedOut.model_validate(b) for b in rows(Bed, Bed.bed_number)],
        "doctors": [DoctorOut.model_validate(d) for d in rows(Doctor, Doctor.full_name)],
        "nurses": [NurseOut.model_validate(n) for n in rows(Nurse, Nurse.full_name)],
        "ambulances": [AmbulanceOut.model_validate(a) for a in rows(Ambulance, Ambulance.vehicle_number)],
        "resources": [ResourceOut.model_validate(r) for r in rows(Resource, Resource.name)],
    }
