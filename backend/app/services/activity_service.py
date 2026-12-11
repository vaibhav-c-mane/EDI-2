"""Audit trail: record every successful change (POST/PUT/PATCH/DELETE) with the user who made it."""
import re

from sqlalchemy import select

from app.database import SessionLocal
from app.models import ActivityLog

# (method, path pattern) -> plain-English action. First match wins.
_ACTIONS = [
    ("POST", r"^/api/beds/\d+/allocate$", "Allocated a bed"),
    ("POST", r"^/api/beds/\d+/release$", "Released a bed"),
    ("PATCH", r"^/api/beds/\d+/status$", "Changed a bed's status"),
    ("POST", r"^/api/beds$", "Added a bed"),
    ("POST", r"^/api/patients$", "Added a patient"),
    ("PUT", r"^/api/patients/\d+$", "Edited a patient"),
    ("POST", r"^/api/patients/\d+/discharge$", "Discharged a patient"),
    ("POST", r"^/api/patients/recalculate-priorities$", "Recalculated priorities"),
    ("POST", r"^/api/coordination/transfer$", "Transferred a patient"),
    ("POST", r"^/api/coordination/recommendations$", "Saved a transfer recommendation"),
    ("PATCH", r"^/api/coordination/recommendations/\d+$", "Decided a transfer recommendation"),
    ("POST", r"^/api/requirements/\d+/allocate$", "Allocated a resource"),
    ("POST", r"^/api/requirements/\d+/release$", "Released a resource"),
    ("POST", r"^/api/requirements$", "Added a resource requirement"),
    ("POST", r"^/api/resources/\d+/restock$", "Restocked a resource"),
    ("POST", r"^/api/resources$", "Added a resource"),
    ("POST", r"^/api/alerts/scan$", "Ran a shortage scan"),
    ("POST", r"^/api/alerts/\d+/acknowledge$", "Acknowledged an alert"),
    ("POST", r"^/api/alerts/\d+/resolve$", "Resolved an alert"),
    ("POST", r"^/api/alerts$", "Raised an alert"),
    ("POST", r"^/api/auth/users$", "Added a user"),
    ("POST", r"^/api/auth/users/\d+/reset-password$", "Reset a user's password"),
    ("DELETE", r"^/api/auth/users/\d+$", "Removed a user"),
    ("POST", r"^/api/auth/change-password$", "Changed own password"),
]
_COMPILED = [(m, re.compile(p), a) for m, p, a in _ACTIONS]
_NOUNS = {"hospitals": "hospital", "doctors": "doctor", "nurses": "nurse", "ambulances": "ambulance",
          "staff": "staff record", "beds": "bed", "patients": "patient", "resources": "resource"}
_VERB = {"POST": "Added", "PUT": "Edited", "PATCH": "Updated", "DELETE": "Removed"}


def describe(method: str, path: str) -> str:
    for m, pattern, action in _COMPILED:
        if m == method and pattern.match(path):
            return action
    parts = [p for p in path.split("/") if p and p != "api"]
    noun = next((_NOUNS[p] for p in parts if p in _NOUNS), parts[0] if parts else "record")
    return f"{_VERB.get(method, method)} a {noun}"


def record(username: str, role: str, method: str, path: str, status_code: int) -> None:
    """Called after a successful change. Never raises: logging must not break the request."""
    try:
        with SessionLocal() as db:
            db.add(ActivityLog(username=username, role=role, method=method, path=path[:200],
                               action=describe(method, path), status_code=status_code))
            db.commit()
    except Exception as exc:  # pragma: no cover
        print(f"[activity] could not record {method} {path}: {exc}")


def recent(db, limit: int = 100, username: str | None = None) -> list[ActivityLog]:
    stmt = select(ActivityLog).order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc()).limit(limit)
    if username:
        stmt = stmt.where(ActivityLog.username == username)
    return list(db.scalars(stmt))
