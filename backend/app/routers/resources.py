from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.constants import RequirementStatus, ResourceName
from app.database import get_db
from app.models import Patient, PatientResourceRequirement, Resource, ResourceAllocation
from app.schemas.common import MessageOut
from app.schemas.resource import (
    AllocationIn, AllocationOut, ReleaseIn, RequirementCreate, RequirementOut, ResourceCreate,
    ResourceOut, ResourceRestockIn, ResourceUpdate,
)
from app.services import resource_service
from app.services.capacity import resource_index

router = APIRouter(prefix="/api", tags=["Resources & Allocation"])


# ------------------------------ resources ------------------------------
@router.get("/resources", response_model=list[ResourceOut])
def list_resources(hospital_id: Optional[int] = None, name: Optional[ResourceName] = None,
                   stock_status: Optional[Literal["Adequate", "Low", "Out of Stock"]] = None,
                   db: Session = Depends(get_db)):
    stmt = select(Resource).order_by(Resource.hospital_id, Resource.name)
    if hospital_id is not None:
        stmt = stmt.where(Resource.hospital_id == hospital_id)
    if name:
        stmt = stmt.where(Resource.name == name)
    items = [ResourceOut.model_validate(r) for r in db.scalars(stmt)]
    if stock_status:
        items = [r for r in items if r.stock_status == stock_status]
    return items


@router.post("/resources", response_model=ResourceOut, status_code=201)
def create_resource(payload: ResourceCreate, db: Session = Depends(get_db)):
    resource = resource_service.create_resource(db, payload.hospital_id, payload.name, payload.total_quantity,
                                                payload.available_quantity, payload.threshold)
    return ResourceOut.model_validate(resource)


@router.put("/resources/{resource_id}", response_model=ResourceOut)
def update_resource(resource_id: int, payload: ResourceUpdate, db: Session = Depends(get_db)):
    resource = resource_service.update_resource(db, resource_id, payload.model_dump(exclude_unset=True))
    return ResourceOut.model_validate(resource)


@router.post("/resources/{resource_id}/restock", response_model=ResourceOut)
def restock_resource(resource_id: int, payload: ResourceRestockIn, db: Session = Depends(get_db)):
    return ResourceOut.model_validate(resource_service.restock_resource(db, resource_id, payload.quantity))


# ------------------------------ requirements ------------------------------
@router.get("/requirements", response_model=list[RequirementOut])
def list_requirements(patient_id: Optional[int] = None, hospital_id: Optional[int] = None,
                      status: Optional[RequirementStatus] = None, include_discharged: bool = False,
                      db: Session = Depends(get_db)):
    stmt = (select(PatientResourceRequirement).join(Patient)
            .order_by(Patient.priority_score.desc(), PatientResourceRequirement.id))
    if patient_id is not None:
        stmt = stmt.where(PatientResourceRequirement.patient_id == patient_id)
    if hospital_id is not None:
        stmt = stmt.where(Patient.hospital_id == hospital_id)
    if status:
        stmt = stmt.where(PatientResourceRequirement.status == status)
    if not include_discharged:
        stmt = stmt.where(Patient.status != "Discharged")
    index = resource_index(db)
    return [RequirementOut(**resource_service.requirement_view(r, index)) for r in db.scalars(stmt)]


@router.post("/requirements", response_model=RequirementOut, status_code=201)
def create_requirement(payload: RequirementCreate, db: Session = Depends(get_db)):
    req = resource_service.create_requirement(db, payload.patient_id, payload.resource_name,
                                              payload.quantity_required, payload.notes)
    return RequirementOut(**resource_service.requirement_view(req, resource_index(db)))


@router.delete("/requirements/{requirement_id}", response_model=MessageOut)
def delete_requirement(requirement_id: int, db: Session = Depends(get_db)):
    resource_service.delete_requirement(db, requirement_id)
    return MessageOut(message=f"Requirement {requirement_id} deleted.")


@router.post("/requirements/{requirement_id}/allocate", response_model=RequirementOut)
def allocate(requirement_id: int, payload: AllocationIn, db: Session = Depends(get_db)):
    req = resource_service.allocate_requirement(db, requirement_id, payload.quantity, payload.notes)
    return RequirementOut(**resource_service.requirement_view(req, resource_index(db)))


@router.post("/requirements/{requirement_id}/release", response_model=RequirementOut)
def release(requirement_id: int, payload: ReleaseIn, db: Session = Depends(get_db)):
    req = resource_service.release_requirement(db, requirement_id, payload.quantity, payload.notes)
    return RequirementOut(**resource_service.requirement_view(req, resource_index(db)))


# ------------------------------ history ------------------------------
@router.get("/allocations", response_model=list[AllocationOut])
def allocation_history(patient_id: Optional[int] = None, hospital_id: Optional[int] = None,
                       limit: int = Query(default=200, ge=1, le=5000), db: Session = Depends(get_db)):
    stmt = select(ResourceAllocation).order_by(ResourceAllocation.performed_at.desc()).limit(limit)
    if patient_id is not None:
        stmt = stmt.where(ResourceAllocation.patient_id == patient_id)
    if hospital_id is not None:
        stmt = stmt.where(ResourceAllocation.hospital_id == hospital_id)
    return [AllocationOut(
        id=a.id, requirement_id=a.requirement_id, patient_id=a.patient_id, patient_name=a.patient.full_name,
        resource_id=a.resource_id, resource_name=a.resource.name, unit=a.resource.unit,
        hospital_id=a.hospital_id, hospital_name=a.hospital.name, quantity=a.quantity, action=a.action,
        notes=a.notes, performed_at=a.performed_at,
    ) for a in db.scalars(stmt)]
