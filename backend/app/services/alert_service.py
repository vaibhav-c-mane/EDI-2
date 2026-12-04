"""Keeps the alerts table in sync with the shortages detected in live data."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.exceptions import ServiceError, not_found
from app.models import Alert
from app.services.common import require_exists
from app.services.shortage_service import detect_shortages
from app.models import Hospital
from app.utils import utcnow

SEVERITY_RANK = {"Info": 0, "Warning": 1, "Critical": 2}


def sync_alerts(db: Session) -> dict:
    """Create alerts for new shortages, update changed ones (re-activating on
    escalation) and auto-resolve alerts whose condition has cleared.
    Does NOT commit - the caller owns the transaction."""
    db.flush()
    shortages = detect_shortages(db)
    open_alerts = db.scalars(
        select(Alert).where(Alert.source == "AUTO", Alert.status != "Resolved")
    ).all()
    open_by_key = {a.alert_key: a for a in open_alerts}
    seen: set[str] = set()
    created = updated = resolved = 0
    now = utcnow()

    for s in shortages:
        seen.add(s.key)
        alert = open_by_key.get(s.key)
        if alert is None:
            db.add(Alert(
                hospital_id=s.hospital_id, alert_type=s.shortage_type, severity=s.severity,
                title=s.title, message=s.message, alert_key=s.key, source="AUTO", status="Active",
            ))
            created += 1
        elif alert.message != s.message or alert.severity != s.severity:
            if SEVERITY_RANK[s.severity] > SEVERITY_RANK[alert.severity] and alert.status == "Acknowledged":
                alert.status = "Active"  # escalated -> needs attention again
                alert.acknowledged_at = None
            alert.severity = s.severity
            alert.message = s.message
            alert.title = s.title
            updated += 1

    for key, alert in open_by_key.items():
        if key not in seen:
            alert.status = "Resolved"
            alert.resolved_at = now
            alert.resolution_note = "Auto-resolved: shortage condition is no longer detected."
            resolved += 1

    db.flush()
    return {
        "shortages_detected": len(shortages),
        "alerts_created": created,
        "alerts_updated": updated,
        "alerts_auto_resolved": resolved,
    }


def acknowledge_alert(db: Session, alert_id: int) -> Alert:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise not_found("Alert", alert_id)
    if alert.status == "Resolved":
        raise ServiceError(409, "This alert is already resolved.")
    if alert.status == "Acknowledged":
        raise ServiceError(409, "This alert is already acknowledged.")
    alert.status = "Acknowledged"
    alert.acknowledged_at = utcnow()
    db.commit()
    return alert


def resolve_alert(db: Session, alert_id: int, note: str | None) -> Alert:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise not_found("Alert", alert_id)
    if alert.status == "Resolved":
        raise ServiceError(409, "This alert is already resolved.")
    if alert.source == "AUTO":
        active_keys = {s.key for s in detect_shortages(db)}
        if alert.alert_key in active_keys:
            raise ServiceError(
                409,
                "The shortage behind this alert is still present in the data, so it cannot be "
                "resolved yet. Fix the shortage (release/restock/update status) - the alert will "
                "then resolve automatically - or acknowledge it for now.",
            )
    alert.status = "Resolved"
    alert.resolved_at = utcnow()
    alert.resolution_note = note or "Resolved manually by administrator."
    db.commit()
    return alert


def create_manual_alert(db: Session, hospital_id: int, severity: str, title: str, message: str) -> Alert:
    require_exists(db, Hospital, hospital_id, "hospital_id")
    alert = Alert(hospital_id=hospital_id, alert_type="MANUAL", severity=severity, title=title,
                  message=message, alert_key=None, source="MANUAL", status="Active")
    db.add(alert)
    db.commit()
    return alert


def open_alert_counts(db: Session) -> dict:
    rows = db.execute(
        select(Alert.severity, func.count(Alert.id)).where(Alert.status != "Resolved").group_by(Alert.severity)
    )
    counts = {"Critical": 0, "Warning": 0, "Info": 0}
    for severity, n in rows:
        counts[severity] = n
    counts["total"] = sum(counts.values())
    return counts
