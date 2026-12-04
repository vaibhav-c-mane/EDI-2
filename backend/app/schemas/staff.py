from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.constants import Shift, StaffStatus
from app.schemas.common import ORMModel


class StaffStatusIn(BaseModel):
    status: StaffStatus


class DoctorCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    hospital_id: int
    specialization: str = Field(min_length=2, max_length=80)
    status: StaffStatus = "Available"
    shift: Shift = "Morning"
    phone: Optional[str] = Field(default=None, max_length=20)
    years_experience: int = Field(default=0, ge=0, le=60)


class DoctorUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    hospital_id: Optional[int] = None
    specialization: Optional[str] = Field(default=None, min_length=2, max_length=80)
    status: Optional[StaffStatus] = None
    shift: Optional[Shift] = None
    phone: Optional[str] = Field(default=None, max_length=20)
    years_experience: Optional[int] = Field(default=None, ge=0, le=60)


class DoctorOut(ORMModel):
    id: int
    full_name: str
    hospital_id: int
    hospital_name: Optional[str]
    specialization: str
    status: str
    shift: str
    phone: Optional[str]
    years_experience: int
    updated_at: datetime


class NurseCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    hospital_id: int
    department: str = Field(min_length=2, max_length=80)
    status: StaffStatus = "Available"
    shift: Shift = "Morning"
    phone: Optional[str] = Field(default=None, max_length=20)


class NurseUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    hospital_id: Optional[int] = None
    department: Optional[str] = Field(default=None, min_length=2, max_length=80)
    status: Optional[StaffStatus] = None
    shift: Optional[Shift] = None
    phone: Optional[str] = Field(default=None, max_length=20)


class NurseOut(ORMModel):
    id: int
    full_name: str
    hospital_id: int
    hospital_name: Optional[str]
    department: str
    status: str
    shift: str
    phone: Optional[str]
    updated_at: datetime
