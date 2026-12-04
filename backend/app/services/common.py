"""Helpers shared by services."""
from typing import TypeVar

from sqlalchemy.orm import Session

from app.exceptions import ServiceError, not_found

T = TypeVar("T")


def get_or_404(db: Session, model: type[T], entity_id: int, label: str) -> T:
    obj = db.get(model, entity_id)
    if obj is None:
        raise not_found(label, entity_id)
    return obj


def require_exists(db: Session, model, entity_id: int, label: str) -> None:
    """Validate a foreign key before writing (gives a clear 400 instead of a DB error)."""
    if db.get(model, entity_id) is None:
        raise ServiceError(400, f"Invalid {label}: id {entity_id} does not exist.")


def commit_with_alert_sync(db: Session) -> None:
    """Flush pending changes, re-run shortage detection so alerts reflect the new
    state, then commit everything in ONE transaction."""
    from app.services.alert_service import sync_alerts  # local import avoids a cycle

    db.flush()
    sync_alerts(db)
    db.commit()
