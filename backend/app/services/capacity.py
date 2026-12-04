"""Aggregated, per-hospital capacity metrics computed with GROUP BY queries.

Used by shortage detection, the dashboard, reports and multi-hospital
coordination so that every screen works from the same numbers.
"""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Ambulance, Bed, Doctor, Hospital, Nurse, Patient, PatientResourceRequirement, Resource
from app.utils import pct

STATUS_KEY = {
    "Available": "available",
    "Occupied": "occupied",
    "Maintenance": "maintenance",
    "Busy": "busy",
    "Off-Duty": "off_duty",
    "On-Trip": "on_trip",
}


def _blank() -> dict:
    metrics = {}
    for prefix in ("general", "icu"):
        for key in ("total", "available", "occupied", "maintenance"):
            metrics[f"{prefix}_{key}"] = 0
    for prefix in ("doctors", "nurses"):
        for key in ("total", "available", "busy", "off_duty"):
            metrics[f"{prefix}_{key}"] = 0
    for key in ("total", "available", "on_trip", "maintenance"):
        metrics[f"ambulances_{key}"] = 0
    metrics.update(
        active_patients=0, waiting_patients=0, admitted_patients=0,
        critical_patients=0, high_priority_patients=0,
        waiting_icu_demand=0, waiting_general_demand=0,
    )
    return metrics


def compute_capacity(db: Session) -> dict[int, dict]:
    hospitals = db.scalars(select(Hospital).order_by(Hospital.id)).all()
    cap: dict[int, dict] = {
        h.id: {"hospital_id": h.id, "hospital_name": h.name, **_blank()} for h in hospitals
    }

    # Beds by type + status
    rows = db.execute(
        select(Bed.hospital_id, Bed.bed_type, Bed.status, func.count(Bed.id))
        .group_by(Bed.hospital_id, Bed.bed_type, Bed.status)
    )
    for hospital_id, bed_type, status, n in rows:
        prefix = "icu" if bed_type == "ICU" else "general"
        cap[hospital_id][f"{prefix}_total"] += n
        cap[hospital_id][f"{prefix}_{STATUS_KEY[status]}"] += n

    # Doctors / nurses / ambulances by status
    for model, prefix in ((Doctor, "doctors"), (Nurse, "nurses"), (Ambulance, "ambulances")):
        rows = db.execute(
            select(model.hospital_id, model.status, func.count(model.id))
            .group_by(model.hospital_id, model.status)
        )
        for hospital_id, status, n in rows:
            cap[hospital_id][f"{prefix}_total"] += n
            cap[hospital_id][f"{prefix}_{STATUS_KEY[status]}"] += n

    # Active (not discharged) patients
    rows = db.execute(
        select(Patient.hospital_id, Patient.status, Patient.priority_level, func.count(Patient.id))
        .where(Patient.status != "Discharged")
        .group_by(Patient.hospital_id, Patient.status, Patient.priority_level)
    )
    for hospital_id, status, level, n in rows:
        c = cap[hospital_id]
        c["active_patients"] += n
        c["waiting_patients" if status == "Waiting" else "admitted_patients"] += n
        if level == "Critical":
            c["critical_patients"] += n
        elif level == "High":
            c["high_priority_patients"] += n

    # Unmet bed demand: active patients that need a bed but do not hold one
    rows = db.execute(
        select(Patient.hospital_id, Patient.required_bed_type, func.count(Patient.id))
        .outerjoin(Bed, Bed.patient_id == Patient.id)
        .where(Patient.status != "Discharged", Patient.required_bed_type != "None", Bed.id.is_(None))
        .group_by(Patient.hospital_id, Patient.required_bed_type)
    )
    for hospital_id, bed_type, n in rows:
        key = "waiting_icu_demand" if bed_type == "ICU" else "waiting_general_demand"
        cap[hospital_id][key] += n

    # Derived utilisation figures
    for c in cap.values():
        for prefix in ("general", "icu"):
            in_service = c[f"{prefix}_total"] - c[f"{prefix}_maintenance"]
            c[f"{prefix}_in_service"] = in_service
            c[f"{prefix}_utilization"] = pct(c[f"{prefix}_occupied"], in_service)
    return cap


def pending_resource_demand(db: Session) -> dict[tuple[int, str], int]:
    """Outstanding (not yet allocated) quantity per (hospital_id, resource_name)."""
    rows = db.execute(
        select(
            Patient.hospital_id,
            PatientResourceRequirement.resource_name,
            func.sum(PatientResourceRequirement.quantity_required - PatientResourceRequirement.quantity_allocated),
        )
        .join(Patient, Patient.id == PatientResourceRequirement.patient_id)
        .where(
            Patient.status != "Discharged",
            PatientResourceRequirement.quantity_allocated < PatientResourceRequirement.quantity_required,
        )
        .group_by(Patient.hospital_id, PatientResourceRequirement.resource_name)
    )
    return {(hid, name): int(total or 0) for hid, name, total in rows}


def resource_index(db: Session) -> dict[tuple[int, str], Resource]:
    """All Resource rows keyed by (hospital_id, name)."""
    return {(r.hospital_id, r.name): r for r in db.scalars(select(Resource)).all()}
