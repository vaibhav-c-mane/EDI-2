from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.constants import AmbulanceStatus, AmbulanceType
from app.schemas.common import ORMModel


class AmbulanceCreate(BaseModel):
    vehicle_number: str = Field(min_length=3, max_length=20)
    hospital_id: int
    ambulance_type: AmbulanceType
    current_location: str = Field(min_length=2, max_length=150)
    status: AmbulanceStatus = "Available"
    driver_name: Optional[str] = Field(default=None, max_length=120)
    driver_phone: Optional[str] = Field(default=None, max_length=20)


class AmbulanceUpdate(BaseModel):
    vehicle_number: Optional[str] = Field(default=None, min_length=3, max_length=20)
    hospital_id: Optional[int] = None
    ambulance_type: Optional[AmbulanceType] = None
    current_location: Optional[str] = Field(default=None, min_length=2, max_length=150)
    status: Optional[AmbulanceStatus] = None
    driver_name: Optional[str] = Field(default=None, max_length=120)
    driver_phone: Optional[str] = Field(default=None, max_length=20)


class AmbulanceStatusIn(BaseModel):
    status: AmbulanceStatus
    current_location: Optional[str] = Field(default=None, min_length=2, max_length=150)


class AmbulanceOut(ORMModel):
    id: int
    vehicle_number: str
    hospital_id: int
    hospital_name: Optional[str]
    ambulance_type: str
    current_location: str
    status: str
    driver_name: Optional[str]
    driver_phone: Optional[str]
    updated_at: datetime
