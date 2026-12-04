from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.constants import HospitalType
from app.schemas.common import ORMModel


class HospitalBase(BaseModel):
    name: str = Field(min_length=3, max_length=150)
    hospital_type: HospitalType = "Government"
    address: str = Field(min_length=3, max_length=255)
    city: str = Field(min_length=2, max_length=100)
    phone: str = Field(min_length=5, max_length=20)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    emergency_capable: bool = True


class HospitalCreate(HospitalBase):
    pass


class HospitalUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=3, max_length=150)
    hospital_type: Optional[HospitalType] = None
    address: Optional[str] = Field(default=None, min_length=3, max_length=255)
    city: Optional[str] = Field(default=None, min_length=2, max_length=100)
    phone: Optional[str] = Field(default=None, min_length=5, max_length=20)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    emergency_capable: Optional[bool] = None


class HospitalOut(ORMModel):
    id: int
    name: str
    hospital_type: str
    address: str
    city: str
    phone: str
    latitude: float
    longitude: float
    emergency_capable: bool
    created_at: datetime
