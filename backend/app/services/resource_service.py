"""Resource stock management and patient resource allocation.

Guarantees: no negative stock, no allocation beyond availability (checked here
under a row lock AND by CHECK constraints), and every change is written to
resource_allocations as history.
"""
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.constants import RESOURCE_CATALOG
from app.exceptions import ServiceError, not_found
from app.models import Hospital, Patient, PatientResourceRequirement, Resource, ResourceAllocation
from app.services.common import commit_with_alert_sync, require_exists


def requirement_status(req: PatientResourceRequirement) -> str:
    if req.quantity_allocated == 0:
        return "Pending"
    if req.quantity_allocated < req.quantity_required:
        return "Partially Allocated"
    return "Fulfilled"


# --------------------------- stock management ---------------------------

def create_resource(db: Session, hospital_id: int, name: str, total: int, available: int,
                    threshold: int, sync_alerts: bool = True) -> Resource:
    require_exists(db, Hospital, hospital_id, "hospital_id")
    if db.scalar(select(Resource).where(Resource.hospital_id == hospital_id, Resource.name == name)):
        raise ServiceError(409, f"{name} is already tracked at this hospital. Edit or restock it instead.")
    meta = RESOURCE_CATALOG[name]
    resource = Resource(hospital_id=hospital_id, name=name, category=meta["category"], unit=meta["unit"],
                        is_reusable=meta["reusable"], total_quantity=total,
                        available_quantity=available, threshold=threshold)
    db.add(resource)
    if sync_alerts:
        commit_with_alert_sync(db)
    else:
        db.commit()
    return resource


def update_resource(db: Session, resource_id: int, changes: dict) -> Resource:
    resource = db.scalar(select(Resource).where(Resource.id == resource_id).with_for_update())
    if resource is None:
        raise not_found("Resource", resource_id)
    total = changes.get("total_quantity", resource.total_quantity)
    available = changes.get("available_quantity", resource.available_quantity)
    if available > total:
        raise ServiceError(400, "Available quantity cannot exceed total quantity.")
    in_use_by_patients = sum(
        r.quantity_allocated for r in db.scalars(
            select(PatientResourceRequirement).join(Patient).where(
                Patient.hospital_id == resource.hospital_id,
                PatientResourceRequirement.resource_name == resource.name,
                Patient.status != "Discharged",
            )
        ).all()
    ) if resource.is_reusable else 0
    if total - available < in_use_by_patients:
        raise ServiceError(409, f"{in_use_by_patients} {resource.unit} are currently allocated to patients; "
                                f"total minus available must be at least that amount.")
    for key, value in changes.items():
        setattr(resource, key, value)
    commit_with_alert_sync(db)
    return resource


def restock_resource(db: Session, resource_id: int, quantity: int) -> Resource:
    resource = db.scalar(select(Resource).where(Resource.id == resource_id).with_for_update())
    if resource is None:
        raise not_found("Resource", resource_id)
    resource.total_quantity += quantity
    resource.available_quantity += quantity
    commit_with_alert_sync(db)
    return resource


# --------------------------- requirements ---------------------------

def create_requirement(db: Session, patient_id: int, resource_name: str, quantity_required: int,
                       notes: Optional[str] = None, sync_alerts: bool = True) -> PatientResourceRequirement:
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise ServiceError(400, f"Invalid patient: id {patient_id} does not exist.")
    if patient.status == "Discharged":
        raise ServiceError(409, "Cannot add requirements for a discharged patient.")
    if db.scalar(select(PatientResourceRequirement).where(
            PatientResourceRequirement.patient_id == patient_id,
            PatientResourceRequirement.resource_name == resource_name)):
        raise ServiceError(409, f"Patient already has a requirement for {resource_name}.")
    req = PatientResourceRequirement(patient_id=patient_id, resource_name=resource_name,
                                     quantity_required=quantity_required, quantity_allocated=0,
                                     status="Pending", notes=notes)
    db.add(req)
    if sync_alerts:
        commit_with_alert_sync(db)
    else:
        db.commit()
    return req


def delete_requirement(db: Session, requirement_id: int) -> None:
    req = db.get(PatientResourceRequirement, requirement_id)
    if req is None:
        raise not_found("Requirement", requirement_id)
    if req.quantity_allocated > 0:
        raise ServiceError(409, "This requirement already has allocated quantity. Release it first.")
    db.delete(req)
    commit_with_alert_sync(db)


def _lock_requirement(db: Session, requirement_id: int) -> PatientResourceRequirement:
    req = db.scalar(select(PatientResourceRequirement)
                    .where(PatientResourceRequirement.id == requirement_id).with_for_update())
    if req is None:
        raise not_found("Requirement", requirement_id)
    return req


def _lock_resource(db: Session, hospital_id: int, name: str) -> Optional[Resource]:
    return db.scalar(select(Resource).where(Resource.hospital_id == hospital_id, Resource.name == name)
                     .with_for_update())


def allocate_requirement(db: Session, requirement_id: int, quantity: Optional[int] = None,
                         notes: Optional[str] = None, sync_alerts: bool = True) -> PatientResourceRequirement:
    req = _lock_requirement(db, requirement_id)
    patient = db.get(Patient, req.patient_id)
    if patient.status == "Discharged":
        raise ServiceError(409, "Cannot allocate resources to a discharged patient.")
    remaining = req.quantity_required - req.quantity_allocated
    if remaining <= 0:
        raise ServiceError(409, "This requirement is already fully allocated.")
    qty = quantity if quantity is not None else remaining
    if qty > remaining:
        raise ServiceError(400, f"Requested {qty} but only {remaining} is still required.")

    resource = _lock_resource(db, patient.hospital_id, req.resource_name)
    if resource is None:
        raise ServiceError(409, f"{patient.hospital_name} does not stock {req.resource_name}. "
                                "Use Multi-Hospital Coordination to find it elsewhere.")
    if resource.available_quantity < qty:
        raise ServiceError(409, f"Insufficient {req.resource_name}: requested {qty}, only "
                                f"{resource.available_quantity} {resource.unit} available at "
                                f"{patient.hospital_name}. Use Multi-Hospital Coordination for other hospitals.")

    resource.available_quantity -= qty
    req.quantity_allocated += qty
    req.status = requirement_status(req)
    db.add(ResourceAllocation(requirement_id=req.id, patient_id=patient.id, resource_id=resource.id,
                              hospital_id=patient.hospital_id, quantity=qty, action="ALLOCATE", notes=notes))
    if sync_alerts:
        commit_with_alert_sync(db)
    else:
        db.commit()
    return req


def release_requirement(db: Session, requirement_id: int, quantity: int,
                        notes: Optional[str] = None) -> PatientResourceRequirement:
    req = _lock_requirement(db, requirement_id)
    patient = db.get(Patient, req.patient_id)
    if quantity > req.quantity_allocated:
        raise ServiceError(400, f"Cannot release {quantity}; only {req.quantity_allocated} is allocated.")
    resource = _lock_resource(db, patient.hospital_id, req.resource_name)
    if resource is None:
        raise ServiceError(409, "Resource record not found at the patient's hospital.")
    if not resource.is_reusable:
        raise ServiceError(409, f"{req.resource_name} is consumable and cannot be returned to stock.")
    if resource.available_quantity + quantity > resource.total_quantity:
        raise ServiceError(409, "Release would make available stock exceed the total quantity.")

    resource.available_quantity += quantity
    req.quantity_allocated -= quantity
    req.status = requirement_status(req)
    db.add(ResourceAllocation(requirement_id=req.id, patient_id=patient.id, resource_id=resource.id,
                              hospital_id=patient.hospital_id, quantity=quantity, action="RELEASE",
                              notes=notes))
    commit_with_alert_sync(db)
    return req


def requirement_view(req: PatientResourceRequirement, resources: dict) -> dict:
    """Flatten a requirement with live availability at the patient's hospital."""
    patient = req.patient
    resource = resources.get((patient.hospital_id, req.resource_name))
    meta = RESOURCE_CATALOG.get(req.resource_name, {"unit": "units", "reusable": False})
    local_available = resource.available_quantity if resource else 0
    remaining = req.quantity_required - req.quantity_allocated
    return {
        "id": req.id, "patient_id": patient.id, "patient_code": patient.patient_code,
        "patient_name": patient.full_name, "patient_status": patient.status,
        "priority_level": patient.priority_level, "hospital_id": patient.hospital_id,
        "hospital_name": patient.hospital_name, "resource_name": req.resource_name,
        "unit": resource.unit if resource else meta["unit"], "is_reusable": meta["reusable"],
        "quantity_required": req.quantity_required, "quantity_allocated": req.quantity_allocated,
        "remaining_quantity": remaining, "status": req.status, "local_available": local_available,
        "can_allocate_now": patient.status != "Discharged" and remaining > 0 and local_available > 0,
        "notes": req.notes, "created_at": req.created_at,
    }
