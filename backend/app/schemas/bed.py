from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

from app.constants import BedType
from app.schemas.common import ORMModel


class BedCreate(BaseModel):
    hospital_id: int
    bed_number: str = Field(min_length=1, max_length=20)
    bed_type: BedType
    ward: str = Field(min_length=1, max_length=60)


class BedAllocateIn(BaseModel):
    patient_id: int
    notes: Optional[str] = Field(default=None, max_length=500)


class BedReleaseIn(BaseModel):
    discharge_patient: bool = False
    notes: Optional[str] = Field(default=None, max_length=500)


class BedStatusIn(BaseModel):
    status: Literal["Available", "Maintenance"]


class BedOut(ORMModel):
    id: int
    hospital_id: int
    hospital_name: Optional[str]
    bed_number: str
    bed_type: str
    ward: str
    status: str
    patient_id: Optional[int]
    patient_name: Optional[str]
    patient_code: Optional[str]
    assigned_at: Optional[datetime]
    updated_at: datetime


class BedLogOut(BaseModel):
    id: int
    bed_id: int
    bed_number: str
    bed_type: str
    patient_id: int
    patient_name: str
    hospital_id: int
    hospital_name: str
    action: str
    notes: Optional[str]
    performed_at: datetime
