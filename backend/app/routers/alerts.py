from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.constants import AlertSeverity, AlertStatus, AlertType
from app.database import get_db
from app.models import Alert
from app.schemas.alert import (
    AlertOut, AlertResolveIn, AlertScanResult, ManualAlertCreate, ShortageOut,
)
from app.services import alert_service
from app.services.shortage_service import detect_shortages

router = APIRouter(prefix="/api", tags=["Shortages & Alerts"])


@router.get("/shortages", response_model=list[ShortageOut])
def current_shortages(db: Session = Depends(get_db)):
    """Shortages detected right now from live data (read-only)."""
    return [ShortageOut(**s.to_dict()) for s in detect_shortages(db)]


@router.get("/alerts", response_model=list[AlertOut])
def list_alerts(status: Optional[AlertStatus] = None, severity: Optional[AlertSeverity] = None,
                hospital_id: Optional[int] = None, alert_type: Optional[AlertType] = None,
                open_only: bool = False, db: Session = Depends(get_db)):
    stmt = select(Alert).order_by(Alert.created_at.desc(), Alert.id.desc())
    if status:
        stmt = stmt.where(Alert.status == status)
    if open_only:
        stmt = stmt.where(Alert.status != "Resolved")
    if severity:
        stmt = stmt.where(Alert.severity == severity)
    if hospital_id is not None:
        stmt = stmt.where(Alert.hospital_id == hospital_id)
    if alert_type:
        stmt = stmt.where(Alert.alert_type == alert_type)
    return [AlertOut.model_validate(a) for a in db.scalars(stmt)]


@router.get("/alerts/counts")
def alert_counts(db: Session = Depends(get_db)):
    return alert_service.open_alert_counts(db)


@router.post("/alerts/scan", response_model=AlertScanResult)
def scan(db: Session = Depends(get_db)):
    """Run shortage detection now and synchronise alerts."""
    result = alert_service.sync_alerts(db)
    db.commit()
    return AlertScanResult(**result)


@router.post("/alerts", response_model=AlertOut, status_code=201)
def create_manual_alert(payload: ManualAlertCreate, db: Session = Depends(get_db)):
    alert = alert_service.create_manual_alert(db, payload.hospital_id, payload.severity,
                                              payload.title, payload.message)
    return AlertOut.model_validate(alert)


@router.post("/alerts/{alert_id}/acknowledge", response_model=AlertOut)
def acknowledge(alert_id: int, db: Session = Depends(get_db)):
    return AlertOut.model_validate(alert_service.acknowledge_alert(db, alert_id))


@router.post("/alerts/{alert_id}/resolve", response_model=AlertOut)
def resolve(alert_id: int, payload: AlertResolveIn, db: Session = Depends(get_db)):
    return AlertOut.model_validate(alert_service.resolve_alert(db, alert_id, payload.note))
