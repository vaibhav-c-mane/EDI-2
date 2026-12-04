"""Bed allocation / release with row-level locking and consistency checks.

Guarantees (enforced here AND by DB constraints on the beds table):
  * an occupied bed cannot be assigned again
  * a patient can hold only one bed
  * only valid, non-discharged patients of the SAME hospital can be assigned
  * bed type must match the patient's required bed type
"""
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.exceptions import ServiceError, not_found
from app.models import Bed, BedAllocationLog, Hospital, Patient
from app.services.common import commit_with_alert_sync, require_exists
from app.utils import utcnow


def _lock_bed(db: Session, bed_id: int) -> Bed:
    bed = db.scalar(select(Bed).where(Bed.id == bed_id).with_for_update())
    if bed is None:
        raise not_found("Bed", bed_id)
    return bed


def create_bed(db: Session, hospital_id: int, bed_number: str, bed_type: str, ward: str) -> Bed:
    require_exists(db, Hospital, hospital_id, "hospital_id")
    duplicate = db.scalar(select(Bed).where(Bed.hospital_id == hospital_id, Bed.bed_number == bed_number))
    if duplicate:
        raise ServiceError(409, f"Bed number '{bed_number}' already exists in this hospital.")
    bed = Bed(hospital_id=hospital_id, bed_number=bed_number, bed_type=bed_type, ward=ward, status="Available")
    db.add(bed)
    commit_with_alert_sync(db)
    return bed


def allocate_bed(db: Session, bed_id: int, patient_id: int, notes: Optional[str] = None,
                 sync_alerts: bool = True) -> Bed:
    bed = _lock_bed(db, bed_id)
    if bed.status == "Occupied":
        raise ServiceError(409, f"Bed {bed.bed_number} is already occupied by patient "
                                f"{bed.patient_code or bed.patient_id}.")
    if bed.status == "Maintenance":
        raise ServiceError(409, f"Bed {bed.bed_number} is under maintenance and cannot be allocated.")

    patient = db.scalar(select(Patient).where(Patient.id == patient_id).with_for_update())
    if patient is None:
        raise ServiceError(400, f"Invalid patient: id {patient_id} does not exist.")
    if patient.status == "Discharged":
        raise ServiceError(409, "A discharged patient cannot be allocated a bed.")
    if patient.hospital_id != bed.hospital_id:
        raise ServiceError(409, "Patient is registered at a different hospital. Use Multi-Hospital "
                                "Coordination to find capacity elsewhere.")
    existing = db.scalar(select(Bed).where(Bed.patient_id == patient.id))
    if existing:
        raise ServiceError(409, f"Patient already occupies bed {existing.bed_number}. Release it first.")
    if patient.required_bed_type == "None":
        raise ServiceError(409, "Patient's required bed type is 'None'. Update the patient first.")
    if patient.required_bed_type != bed.bed_type:
        raise ServiceError(409, f"Patient requires a {patient.required_bed_type} bed but "
                                f"{bed.bed_number} is a {bed.bed_type} bed.")

    now = utcnow()
    bed.status = "Occupied"
    bed.patient_id = patient.id
    bed.assigned_at = now
    patient.status = "Admitted"
    patient.admitted_at = patient.admitted_at or now
    db.add(BedAllocationLog(bed_id=bed.id, patient_id=patient.id, hospital_id=bed.hospital_id,
                            action="ALLOCATE", notes=notes))
    if sync_alerts:
        commit_with_alert_sync(db)
    else:
        db.commit()
    return bed


def release_bed_record(db: Session, bed: Bed, notes: Optional[str]) -> int:
    """Free a bed in the current transaction (no commit). Returns the patient id."""
    patient_id = bed.patient_id
    db.add(BedAllocationLog(bed_id=bed.id, patient_id=patient_id, hospital_id=bed.hospital_id,
                            action="RELEASE", notes=notes))
    bed.status = "Available"
    bed.patient_id = None
    bed.assigned_at = None
    db.flush()
    return patient_id


def release_bed(db: Session, bed_id: int, discharge_patient: bool = False, notes: Optional[str] = None) -> Bed:
    from app.services.patient_service import discharge_patient_record  # avoid import cycle

    bed = _lock_bed(db, bed_id)
    if bed.status != "Occupied" or bed.patient_id is None:
        raise ServiceError(409, f"Bed {bed.bed_number} is not occupied.")
    patient = db.get(Patient, bed.patient_id)
    if discharge_patient:
        discharge_patient_record(db, patient, notes or "Discharged on bed release")
    else:
        release_bed_record(db, bed, notes or "Bed released; patient returned to waiting list")
        patient.status = "Waiting"
    commit_with_alert_sync(db)
    db.refresh(bed)
    return bed


def set_bed_status(db: Session, bed_id: int, status: str) -> Bed:
    bed = _lock_bed(db, bed_id)
    if bed.status == "Occupied":
        raise ServiceError(409, "An occupied bed cannot change status. Release it first.")
    bed.status = status
    commit_with_alert_sync(db)
    return bed


def eligible_patients_for_bed(db: Session, bed_id: int) -> list[Patient]:
    bed = db.get(Bed, bed_id)
    if bed is None:
        raise not_found("Bed", bed_id)
    return list(db.scalars(
        select(Patient)
        .outerjoin(Bed, Bed.patient_id == Patient.id)
        .where(
            Patient.hospital_id == bed.hospital_id,
            Patient.status != "Discharged",
            Patient.required_bed_type == bed.bed_type,
            Bed.id.is_(None),
        )
        .order_by(Patient.priority_score.desc(), Patient.waiting_time_minutes.desc())
    ).all())
