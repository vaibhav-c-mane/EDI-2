"""Automatic shortage detection over live PostgreSQL data.

Each detected shortage has a stable `key` (e.g. "ICU_SHORTAGE:3") so the alert
service can create one alert per condition and auto-resolve it when it clears.
"""
import math
from dataclasses import asdict, dataclass, field

from sqlalchemy.orm import Session

from app.constants import (
    GENERAL_WARNING_AVAILABLE_RATIO, ICU_WARNING_AVAILABLE_RATIO, MIN_AVAILABLE_DOCTORS,
    MIN_AVAILABLE_NURSES, PATIENTS_PER_AVAILABLE_DOCTOR, PATIENTS_PER_AVAILABLE_NURSE,
)
from app.services.capacity import compute_capacity, pending_resource_demand, resource_index


@dataclass
class Shortage:
    key: str
    hospital_id: int
    hospital_name: str
    shortage_type: str
    severity: str
    title: str
    message: str
    metrics: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def _bed_shortage(c: dict, prefix: str, label: str, alert_type: str, warn_ratio: float) -> Shortage | None:
    in_service = c[f"{prefix}_in_service"]
    available = c[f"{prefix}_available"]
    occupied = c[f"{prefix}_occupied"]
    demand = c[f"waiting_{prefix}_demand"]
    metrics = {"available": available, "occupied": occupied, "in_service": in_service,
               "maintenance": c[f"{prefix}_maintenance"], "waiting_demand": demand}

    if in_service == 0 and demand == 0:
        return None  # hospital has no such beds and nobody needs one
    severity = None
    if available == 0:
        severity = "Critical"
        msg = (f"No {label} beds available ({occupied}/{in_service} in-service beds occupied). "
               f"{demand} patient(s) waiting for a {label} bed.")
    elif demand > available:
        severity = "Critical"
        msg = (f"{label} demand exceeds supply: {demand} waiting patient(s) but only "
               f"{available} {label} bed(s) free.")
    elif in_service and available / in_service <= warn_ratio:
        severity = "Warning"
        msg = (f"Only {available} of {in_service} {label} beds free "
               f"(<= {int(warn_ratio * 100)}% threshold).")
    if severity is None:
        return None
    return Shortage(
        key=f"{alert_type}:{c['hospital_id']}", hospital_id=c["hospital_id"],
        hospital_name=c["hospital_name"], shortage_type=alert_type, severity=severity,
        title=f"{label} bed shortage", message=msg, metrics=metrics,
    )


def _staff_shortage(c: dict, prefix: str, label: str, alert_type: str,
                    per_staff: int, minimum: int) -> Shortage | None:
    available = c[f"{prefix}_available"]
    patients = c["active_patients"]
    required = max(minimum, math.ceil(patients / per_staff))
    if available >= required:
        return None
    severity = "Critical" if available == 0 or available * 2 < required else "Warning"
    return Shortage(
        key=f"{alert_type}:{c['hospital_id']}", hospital_id=c["hospital_id"],
        hospital_name=c["hospital_name"], shortage_type=alert_type, severity=severity,
        title=f"{label} shortage",
        message=(f"Only {available} {label.lower()}(s) available for {patients} active patient(s); "
                 f"at least {required} recommended (1 per {per_staff} patients, minimum {minimum})."),
        metrics={"available": available, "total": c[f"{prefix}_total"],
                 "active_patients": patients, "required": required},
    )


def detect_shortages(db: Session) -> list[Shortage]:
    capacity = compute_capacity(db)
    demand = pending_resource_demand(db)
    shortages: list[Shortage] = []

    for c in capacity.values():
        for item in (
            _bed_shortage(c, "icu", "ICU", "ICU_SHORTAGE", ICU_WARNING_AVAILABLE_RATIO),
            _bed_shortage(c, "general", "General", "GENERAL_BED_SHORTAGE", GENERAL_WARNING_AVAILABLE_RATIO),
            _staff_shortage(c, "doctors", "Doctor", "DOCTOR_SHORTAGE",
                            PATIENTS_PER_AVAILABLE_DOCTOR, MIN_AVAILABLE_DOCTORS),
            _staff_shortage(c, "nurses", "Nurse", "NURSE_SHORTAGE",
                            PATIENTS_PER_AVAILABLE_NURSE, MIN_AVAILABLE_NURSES),
        ):
            if item:
                shortages.append(item)

        if c["ambulances_total"] > 0 and c["ambulances_available"] == 0:
            shortages.append(Shortage(
                key=f"AMBULANCE_SHORTAGE:{c['hospital_id']}", hospital_id=c["hospital_id"],
                hospital_name=c["hospital_name"], shortage_type="AMBULANCE_SHORTAGE",
                severity="Critical", title="No ambulance available",
                message=(f"All {c['ambulances_total']} ambulance(s) are on a trip or under maintenance "
                         f"({c['ambulances_on_trip']} on-trip, {c['ambulances_maintenance']} maintenance)."),
                metrics={"total": c["ambulances_total"], "on_trip": c["ambulances_on_trip"],
                         "maintenance": c["ambulances_maintenance"]},
            ))

    for (hospital_id, name), res in resource_index(db).items():
        pending = demand.get((hospital_id, name), 0)
        severity, msg = None, ""
        if res.available_quantity == 0:
            severity = "Critical"
            msg = f"{name} is out of stock (0 of {res.total_quantity} {res.unit} available)."
        elif pending > res.available_quantity:
            severity = "Critical"
            msg = (f"Pending patient demand for {name} ({pending} {res.unit}) exceeds available stock "
                   f"({res.available_quantity} {res.unit}).")
        elif res.available_quantity <= res.threshold:
            severity = "Warning"
            msg = (f"{name} is low: {res.available_quantity} {res.unit} available, at or below the "
                   f"threshold of {res.threshold}.")
        if pending and severity and "Pending" not in msg:
            msg += f" {pending} {res.unit} still requested by patients."
        if severity:
            shortages.append(Shortage(
                key=f"RESOURCE_SHORTAGE:{hospital_id}:{name}", hospital_id=hospital_id,
                hospital_name=res.hospital_name or "", shortage_type="RESOURCE_SHORTAGE",
                severity=severity, title=f"{name} shortage", message=msg,
                metrics={"resource": name, "available": res.available_quantity,
                         "total": res.total_quantity, "threshold": res.threshold,
                         "pending_demand": pending},
            ))

    severity_rank = {"Critical": 0, "Warning": 1, "Info": 2}
    shortages.sort(key=lambda s: (severity_rank[s.severity], s.hospital_id, s.shortage_type))
    return shortages
