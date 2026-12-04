from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, model_validator

from app.constants import ResourceName
from app.schemas.common import ORMModel


class ResourceCreate(BaseModel):
    hospital_id: int
    name: ResourceName
    total_quantity: int = Field(ge=0, le=100000)
    available_quantity: int = Field(ge=0, le=100000)
    threshold: int = Field(default=0, ge=0, le=100000)

    @model_validator(mode="after")
    def check_quantities(self):
        if self.available_quantity > self.total_quantity:
            raise ValueError("available_quantity cannot exceed total_quantity")
        return self


class ResourceUpdate(BaseModel):
    total_quantity: Optional[int] = Field(default=None, ge=0, le=100000)
    available_quantity: Optional[int] = Field(default=None, ge=0, le=100000)
    threshold: Optional[int] = Field(default=None, ge=0, le=100000)


class ResourceRestockIn(BaseModel):
    quantity: int = Field(gt=0, le=100000)


class ResourceOut(ORMModel):
    id: int
    hospital_id: int
    hospital_name: Optional[str]
    name: str
    category: str
    unit: str
    total_quantity: int
    available_quantity: int
    used_quantity: int
    threshold: int
    is_reusable: bool
    stock_status: str
    updated_at: datetime


class RequirementCreate(BaseModel):
    patient_id: int
    resource_name: ResourceName
    quantity_required: int = Field(gt=0, le=1000)
    notes: Optional[str] = Field(default=None, max_length=500)


class AllocationIn(BaseModel):
    # None = allocate everything that is still outstanding
    quantity: Optional[int] = Field(default=None, gt=0, le=1000)
    notes: Optional[str] = Field(default=None, max_length=500)


class ReleaseIn(BaseModel):
    quantity: int = Field(gt=0, le=1000)
    notes: Optional[str] = Field(default=None, max_length=500)


class RequirementOut(BaseModel):
    id: int
    patient_id: int
    patient_code: Optional[str]
    patient_name: str
    patient_status: str
    priority_level: str
    hospital_id: int
    hospital_name: str
    resource_name: str
    unit: str
    is_reusable: bool
    quantity_required: int
    quantity_allocated: int
    remaining_quantity: int
    status: str
    local_available: int
    can_allocate_now: bool
    notes: Optional[str]
    created_at: datetime


class AllocationOut(BaseModel):
    id: int
    requirement_id: Optional[int]
    patient_id: int
    patient_name: str
    resource_id: int
    resource_name: str
    unit: str
    hospital_id: int
    hospital_name: str
    quantity: int
    action: str
    notes: Optional[str]
    performed_at: datetime
