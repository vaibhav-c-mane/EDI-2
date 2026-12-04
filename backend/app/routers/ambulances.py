from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.constants import AmbulanceStatus, AmbulanceType
from app.database import get_db
from app.exceptions import ServiceError
from app.models import Ambulance, Hospital
from app.schemas.ambulance import AmbulanceCreate, AmbulanceOut, AmbulanceStatusIn, AmbulanceUpdate
from app.schemas.common import MessageOut
from app.services.common import commit_with_alert_sync, get_or_404, require_exists

router = APIRouter(prefix="/api/ambulances", tags=["Ambulances"])


def _check_vehicle(db: Session, number: str, exclude_id: int | None = None) -> None:
    existing = db.scalar(select(Ambulance).where(Ambulance.vehicle_number == number))
    if existing and existing.id != exclude_id:
        raise ServiceError(409, f"Vehicle number '{number}' is already registered.")


@router.get("", response_model=list[AmbulanceOut])
def list_ambulances(hospital_id: Optional[int] = None, status: Optional[AmbulanceStatus] = None,
                    ambulance_type: Optional[AmbulanceType] = None, db: Session = Depends(get_db)):
    stmt = select(Ambulance).order_by(Ambulance.hospital_id, Ambulance.vehicle_number)
    if hospital_id is not None:
        stmt = stmt.where(Ambulance.hospital_id == hospital_id)
    if status:
        stmt = stmt.where(Ambulance.status == status)
    if ambulance_type:
        stmt = stmt.where(Ambulance.ambulance_type == ambulance_type)
    return [AmbulanceOut.model_validate(a) for a in db.scalars(stmt)]


@router.post("", response_model=AmbulanceOut, status_code=201)
def create_ambulance(payload: AmbulanceCreate, db: Session = Depends(get_db)):
    require_exists(db, Hospital, payload.hospital_id, "hospital_id")
    _check_vehicle(db, payload.vehicle_number)
    ambulance = Ambulance(**payload.model_dump())
    db.add(ambulance)
    commit_with_alert_sync(db)
    return AmbulanceOut.model_validate(ambulance)


@router.put("/{ambulance_id}", response_model=AmbulanceOut)
def update_ambulance(ambulance_id: int, payload: AmbulanceUpdate, db: Session = Depends(get_db)):
    ambulance = get_or_404(db, Ambulance, ambulance_id, "Ambulance")
    changes = payload.model_dump(exclude_unset=True)
    if "hospital_id" in changes:
        require_exists(db, Hospital, changes["hospital_id"], "hospital_id")
    if "vehicle_number" in changes:
        _check_vehicle(db, changes["vehicle_number"], exclude_id=ambulance_id)
    for key, value in changes.items():
        setattr(ambulance, key, value)
    commit_with_alert_sync(db)
    return AmbulanceOut.model_validate(ambulance)


@router.patch("/{ambulance_id}/status", response_model=AmbulanceOut)
def set_ambulance_status(ambulance_id: int, payload: AmbulanceStatusIn, db: Session = Depends(get_db)):
    ambulance = get_or_404(db, Ambulance, ambulance_id, "Ambulance")
    ambulance.status = payload.status
    if payload.current_location:
        ambulance.current_location = payload.current_location
    commit_with_alert_sync(db)
    return AmbulanceOut.model_validate(ambulance)


@router.delete("/{ambulance_id}", response_model=MessageOut)
def delete_ambulance(ambulance_id: int, db: Session = Depends(get_db)):
    db.delete(get_or_404(db, Ambulance, ambulance_id, "Ambulance"))
    commit_with_alert_sync(db)
    return MessageOut(message=f"Ambulance {ambulance_id} deleted.")
