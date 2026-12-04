"""Patient create/update/discharge with automatic priority scoring."""
from typing import Optional

from sqlalchemy import asc, desc, or_, select
from sqlalchemy.orm import Session

from app.exceptions import ServiceError, not_found
from app.models import Bed, Hospital, Patient, ResourceAllocation, Resource
from app.services.bed_service import release_bed_record
from app.services.common import commit_with_alert_sync, require_exists
from app.services.priority import apply_priority
from app.utils import utcnow

SORTABLE = {
    "priority_score": Patient.priority_score,
    "age": Patient.age,
    "waiting_time_minutes": Patient.waiting_time_minutes,
    "created_at": Patient.created_at,
    "full_name": Patient.full_name,
}


def list_patients(db: Session, search: Optional[str] = None, hospital_id: Optional[int] = None,
                  priority_level: Optional[str] = None, severity: Optional[str] = None,
                  status: Optional[str] = None, required_bed_type: Optional[str] = None,
                  is_emergency: Optional[bool] = None, sort_by: str = "priority_score",
                  sort_order: str = "desc", limit: int = 500) -> list[Patient]:
    stmt = select(Patient)
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(or_(Patient.full_name.ilike(term), Patient.patient_code.ilike(term),
                              Patient.condition.ilike(term)))
    if hospital_id is not None:
        stmt = stmt.where(Patient.hospital_id == hospital_id)
    if priority_level:
        stmt = stmt.where(Patient.priority_level == priority_level)
    if severity:
        stmt = stmt.where(Patient.severity == severity)
    if status:
        stmt = stmt.where(Patient.status == status)
    if required_bed_type:
        stmt = stmt.where(Patient.required_bed_type == required_bed_type)
    if is_emergency is not None:
        stmt = stmt.where(Patient.is_emergency == is_emergency)
    column = SORTABLE.get(sort_by, Patient.priority_score)
    order = desc if sort_order == "desc" else asc
    stmt = stmt.order_by(order(column), Patient.id).limit(limit)
    return list(db.scalars(stmt).all())


def create_patient(db: Session, data: dict, sync_alerts: bool = True) -> Patient:
    require_exists(db, Hospital, data["hospital_id"], "hospital_id")
    patient = Patient(**data, status="Waiting")
    apply_priority(patient)
    db.add(patient)
    db.flush()
    patient.patient_code = f"PT-{patient.id:04d}"
    if sync_alerts:
        commit_with_alert_sync(db)
    else:
        db.commit()
    return patient


def update_patient(db: Session, patient_id: int, changes: dict) -> Patient:
    patient = db.scalar(select(Patient).where(Patient.id == patient_id).with_for_update())
    if patient is None:
        raise not_found("Patient", patient_id)
    bed = db.scalar(select(Bed).where(Bed.patient_id == patient.id))
    new_status = changes.pop("status", None)

    if "hospital_id" in changes and changes["hospital_id"] != patient.hospital_id:
        require_exists(db, Hospital, changes["hospital_id"], "hospital_id")
        if bed:
            raise ServiceError(409, "Patient currently occupies a bed. Release the bed before "
                                    "changing the hospital.")
        if any(r.quantity_allocated > 0 for r in patient.requirements):
            raise ServiceError(409, "Patient holds allocated resources at the current hospital. "
                                    "Release them before changing the hospital.")
    if bed and "required_bed_type" in changes and changes["required_bed_type"] != bed.bed_type:
        raise ServiceError(409, f"Patient occupies {bed.bed_type} bed {bed.bed_number}. Release it "
                                "before changing the required bed type.")

    for key, value in changes.items():
        setattr(patient, key, value)
    apply_priority(patient)

    if new_status and new_status != patient.status:
        if new_status == "Discharged":
            discharge_patient_record(db, patient, "Discharged via patient update")
        elif new_status == "Waiting":
            if bed:
                raise ServiceError(409, "Patient occupies a bed. Release the bed to move them back to Waiting.")
            patient.status = "Waiting"
            patient.discharged_at = None
        elif new_status == "Admitted":
            if patient.required_bed_type != "None" and not bed:
                raise ServiceError(409, "Allocate a bed from the Beds page to admit this patient.")
            patient.status = "Admitted"
            patient.admitted_at = patient.admitted_at or utcnow()
            patient.discharged_at = None
    commit_with_alert_sync(db)
    return patient


def discharge_patient_record(db: Session, patient: Patient, notes: str) -> None:
    """Discharge inside the current transaction: frees the bed and returns any
    reusable equipment (ventilators, monitors, ...) to stock."""
    if patient.status == "Discharged":
        raise ServiceError(409, "Patient is already discharged.")
    bed = db.scalar(select(Bed).where(Bed.patient_id == patient.id).with_for_update())
    if bed:
        release_bed_record(db, bed, notes)

    for req in patient.requirements:
        if req.quantity_allocated == 0:
            continue
        resource = db.scalar(select(Resource).where(
            Resource.hospital_id == patient.hospital_id, Resource.name == req.resource_name
        ).with_for_update())
        if resource and resource.is_reusable:
            resource.available_quantity = min(resource.total_quantity,
                                              resource.available_quantity + req.quantity_allocated)
            db.add(ResourceAllocation(
                requirement_id=req.id, patient_id=patient.id, resource_id=resource.id,
                hospital_id=patient.hospital_id, quantity=req.quantity_allocated, action="RELEASE",
                notes="Returned to stock on discharge",
            ))
            req.quantity_allocated = 0
            req.status = "Pending"
    patient.status = "Discharged"
    patient.discharged_at = utcnow()
    db.flush()


def discharge_patient(db: Session, patient_id: int, sync_alerts: bool = True) -> Patient:
    patient = db.scalar(select(Patient).where(Patient.id == patient_id).with_for_update())
    if patient is None:
        raise not_found("Patient", patient_id)
    discharge_patient_record(db, patient, "Patient discharged")
    if sync_alerts:
        commit_with_alert_sync(db)
    else:
        db.commit()
    return patient


def recalculate_all_priorities(db: Session) -> int:
    patients = db.scalars(select(Patient)).all()
    for p in patients:
        apply_priority(p)
    db.commit()
    return len(patients)
