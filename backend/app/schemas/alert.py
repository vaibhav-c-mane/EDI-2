from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.constants import AlertSeverity
from app.schemas.common import ORMModel


class AlertOut(ORMModel):
    id: int
    hospital_id: int
    hospital_name: Optional[str]
    alert_type: str
    severity: str
    title: str
    message: str
    alert_key: Optional[str]
    source: str
    status: str
    resolution_note: Optional[str]
    created_at: datetime
    updated_at: datetime
    acknowledged_at: Optional[datetime]
    resolved_at: Optional[datetime]


class ManualAlertCreate(BaseModel):
    hospital_id: int
    severity: AlertSeverity = "Warning"
    title: str = Field(min_length=3, max_length=150)
    message: str = Field(min_length=3, max_length=2000)


class AlertResolveIn(BaseModel):
    note: Optional[str] = Field(default=None, max_length=1000)


class AlertScanResult(BaseModel):
    shortages_detected: int
    alerts_created: int
    alerts_updated: int
    alerts_auto_resolved: int


class ShortageOut(BaseModel):
    key: str
    hospital_id: int
    hospital_name: str
    shortage_type: str
    severity: str
    title: str
    message: str
    metrics: dict
