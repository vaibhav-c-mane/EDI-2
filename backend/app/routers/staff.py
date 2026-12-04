from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.constants import StaffStatus
from app.database import get_db
from app.models import Doctor, Hospital, Nurse
from app.schemas.common import MessageOut
from app.schemas.staff import (
    DoctorCreate, DoctorOut, DoctorUpdate, NurseCreate, NurseOut, NurseUpdate, StaffStatusIn,
)
from app.services.common import commit_with_alert_sync, get_or_404, require_exists

router = APIRouter(prefix="/api", tags=["Staff"])


def _list(db, model, hospital_id, status, search, extra_field):
    stmt = select(model).order_by(model.hospital_id, model.full_name)
    if hospital_id is not None:
        stmt = stmt.where(model.hospital_id == hospital_id)
    if status:
        stmt = stmt.where(model.status == status)
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(or_(model.full_name.ilike(term), extra_field.ilike(term)))
    return db.scalars(stmt).all()


def _create(db, model, payload):
    require_exists(db, Hospital, payload.hospital_id, "hospital_id")
    obj = model(**payload.model_dump())
    db.add(obj)
    commit_with_alert_sync(db)
    return obj


def _update(db, model, obj_id, payload, label):
    obj = get_or_404(db, model, obj_id, label)
    changes = payload.model_dump(exclude_unset=True)
    if "hospital_id" in changes:
        require_exists(db, Hospital, changes["hospital_id"], "hospital_id")
    for key, value in changes.items():
        setattr(obj, key, value)
    commit_with_alert_sync(db)
    return obj


def _delete(db, model, obj_id, label):
    db.delete(get_or_404(db, model, obj_id, label))
    commit_with_alert_sync(db)
    return MessageOut(message=f"{label} {obj_id} deleted.")


# ---------------- Doctors ----------------
@router.get("/doctors", response_model=list[DoctorOut], tags=["Staff"])
def list_doctors(hospital_id: Optional[int] = None, status: Optional[StaffStatus] = None,
                 search: Optional[str] = None, db: Session = Depends(get_db)):
    return [DoctorOut.model_validate(d) for d in _list(db, Doctor, hospital_id, status, search, Doctor.specialization)]


@router.post("/doctors", response_model=DoctorOut, status_code=201)
def create_doctor(payload: DoctorCreate, db: Session = Depends(get_db)):
    return DoctorOut.model_validate(_create(db, Doctor, payload))


@router.put("/doctors/{doctor_id}", response_model=DoctorOut)
def update_doctor(doctor_id: int, payload: DoctorUpdate, db: Session = Depends(get_db)):
    return DoctorOut.model_validate(_update(db, Doctor, doctor_id, payload, "Doctor"))


@router.patch("/doctors/{doctor_id}/status", response_model=DoctorOut)
def set_doctor_status(doctor_id: int, payload: StaffStatusIn, db: Session = Depends(get_db)):
    return DoctorOut.model_validate(_update(db, Doctor, doctor_id, payload, "Doctor"))


@router.delete("/doctors/{doctor_id}", response_model=MessageOut)
def delete_doctor(doctor_id: int, db: Session = Depends(get_db)):
    return _delete(db, Doctor, doctor_id, "Doctor")


# ---------------- Nurses ----------------
@router.get("/nurses", response_model=list[NurseOut])
def list_nurses(hospital_id: Optional[int] = None, status: Optional[StaffStatus] = None,
                search: Optional[str] = None, db: Session = Depends(get_db)):
    return [NurseOut.model_validate(n) for n in _list(db, Nurse, hospital_id, status, search, Nurse.department)]


@router.post("/nurses", response_model=NurseOut, status_code=201)
def create_nurse(payload: NurseCreate, db: Session = Depends(get_db)):
    return NurseOut.model_validate(_create(db, Nurse, payload))


@router.put("/nurses/{nurse_id}", response_model=NurseOut)
def update_nurse(nurse_id: int, payload: NurseUpdate, db: Session = Depends(get_db)):
    return NurseOut.model_validate(_update(db, Nurse, nurse_id, payload, "Nurse"))


@router.patch("/nurses/{nurse_id}/status", response_model=NurseOut)
def set_nurse_status(nurse_id: int, payload: StaffStatusIn, db: Session = Depends(get_db)):
    return NurseOut.model_validate(_update(db, Nurse, nurse_id, payload, "Nurse"))


@router.delete("/nurses/{nurse_id}", response_model=MessageOut)
def delete_nurse(nurse_id: int, db: Session = Depends(get_db)):
    return _delete(db, Nurse, nurse_id, "Nurse")
