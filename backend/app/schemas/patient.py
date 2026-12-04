from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.constants import Gender, PatientStatus, RequiredBedType, Severity
from app.schemas.common import ORMModel


class PriorityReason(BaseModel):
    factor: str
    points: int
    detail: str


class PriorityInput(BaseModel):
    age: int = Field(ge=0, le=120)
    severity: Severity
    is_emergency: bool = False
    waiting_time_minutes: int = Field(default=0, ge=0, le=10080)
    spo2: Optional[int] = Field(default=None, ge=50, le=100)
    heart_rate: Optional[int] = Field(default=None, ge=20, le=250)


class PriorityResult(BaseModel):
    score: int
    level: str
    reasons: list[PriorityReason]


class PatientCreate(PriorityInput):
    full_name: str = Field(min_length=2, max_length=120)
    gender: Gender
    condition: str = Field(min_length=2, max_length=150)
    hospital_id: int
    required_bed_type: RequiredBedType = "None"
    notes: Optional[str] = Field(default=None, max_length=2000)


class PatientUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    age: Optional[int] = Field(default=None, ge=0, le=120)
    gender: Optional[Gender] = None
    condition: Optional[str] = Field(default=None, min_length=2, max_length=150)
    severity: Optional[Severity] = None
    is_emergency: Optional[bool] = None
    waiting_time_minutes: Optional[int] = Field(default=None, ge=0, le=10080)
    spo2: Optional[int] = Field(default=None, ge=50, le=100)
    heart_rate: Optional[int] = Field(default=None, ge=20, le=250)
    hospital_id: Optional[int] = None
    required_bed_type: Optional[RequiredBedType] = None
    status: Optional[PatientStatus] = None
    notes: Optional[str] = Field(default=None, max_length=2000)


class RequirementBrief(ORMModel):
    id: int
    resource_name: str
    quantity_required: int
    quantity_allocated: int
    status: str


class PatientOut(ORMModel):
    id: int
    patient_code: Optional[str]
    full_name: str
    age: int
    gender: str
    condition: str
    severity: str
    is_emergency: bool
    waiting_time_minutes: int
    spo2: Optional[int]
    heart_rate: Optional[int]
    hospital_id: int
    hospital_name: Optional[str]
    required_bed_type: str
    status: str
    priority_score: int
    priority_level: str
    priority_reasons: list[PriorityReason]
    bed_id: Optional[int]
    bed_number: Optional[str]
    notes: Optional[str]
    admitted_at: Optional[datetime]
    discharged_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class PatientDetailOut(PatientOut):
    requirements: list[RequirementBrief]
