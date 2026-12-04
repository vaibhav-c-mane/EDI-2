"""Reports and CSV exports built from live data."""
import csv
import io
from collections import Counter, defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.constants import PriorityLevel, values
from app.exceptions import ServiceError
from app.models import (
    Alert, Ambulance, Bed, BedAllocationLog, Hospital, Patient, Resource, ResourceAllocation,
)
from app.services.capacity import compute_capacity
from app.services.shortage_service import detect_shortages
from app.utils import pct


def _age_group(age: int) -> str:
    if age < 13:
        return "0-12"
    if age < 18:
        return "13-17"
    if age < 40:
        return "18-39"
    if age < 65:
        return "40-64"
    return "65+"


def allocation_history(db: Session, limit: int = 100) -> list[dict]:
    resource_rows = db.scalars(select(ResourceAllocation).order_by(ResourceAllocation.performed_at.desc())
                               .limit(limit)).all()
    bed_rows = db.scalars(select(BedAllocationLog).order_by(BedAllocationLog.performed_at.desc())
                          .limit(limit)).all()
    history = [
        {"kind": "Resource", "action": r.action, "patient": r.patient.full_name,
         "patient_code": r.patient.patient_code, "hospital": r.hospital.name,
         "item": r.resource.name, "quantity": r.quantity, "notes": r.notes, "performed_at": r.performed_at}
        for r in resource_rows
    ] + [
        {"kind": "Bed", "action": b.action, "patient": b.patient.full_name,
         "patient_code": b.patient.patient_code, "hospital": b.hospital.name,
         "item": f"{b.bed.bed_type} bed {b.bed.bed_number}", "quantity": 1, "notes": b.notes,
         "performed_at": b.performed_at}
        for b in bed_rows
    ]
    history.sort(key=lambda h: h["performed_at"], reverse=True)
    return history[:limit]


def report_summary(db: Session) -> dict:
    patients = db.scalars(select(Patient)).all()
    active = [p for p in patients if p.status != "Discharged"]
    cap = compute_capacity(db)
    resources = db.scalars(select(Resource).order_by(Resource.hospital_id, Resource.name)).all()

    by_hospital_priority = defaultdict(lambda: {lvl: 0 for lvl in values(PriorityLevel)})
    for p in active:
        by_hospital_priority[p.hospital_name][p.priority_level] += 1

    return {
        "patient_statistics": {
            "total": len(patients),
            "active": len(active),
            "by_status": dict(Counter(p.status for p in patients)),
            "by_gender": dict(Counter(p.gender for p in patients)),
            "by_severity": dict(Counter(p.severity for p in active)),
            "by_age_group": dict(sorted(Counter(_age_group(p.age) for p in active).items())),
            "emergency_cases": sum(1 for p in active if p.is_emergency),
            "average_waiting_minutes": round(sum(p.waiting_time_minutes for p in active) / len(active), 1)
            if active else 0,
            "average_priority_score": round(sum(p.priority_score for p in active) / len(active), 1)
            if active else 0,
        },
        "priority_distribution": [
            {"level": lvl, "count": sum(1 for p in active if p.priority_level == lvl)}
            for lvl in values(PriorityLevel)
        ],
        "priority_by_hospital": [{"hospital": h, **counts} for h, counts in by_hospital_priority.items()],
        "bed_utilization": [
            {"hospital": c["hospital_name"],
             "general_total": c["general_total"], "general_occupied": c["general_occupied"],
             "general_available": c["general_available"], "general_maintenance": c["general_maintenance"],
             "general_utilization": c["general_utilization"],
             "icu_total": c["icu_total"], "icu_occupied": c["icu_occupied"],
             "icu_available": c["icu_available"], "icu_maintenance": c["icu_maintenance"],
             "icu_utilization": c["icu_utilization"]}
            for c in cap.values()
        ],
        "resource_utilization": [
            {"hospital": r.hospital_name, "resource": r.name, "unit": r.unit, "total": r.total_quantity,
             "available": r.available_quantity, "used": r.used_quantity, "threshold": r.threshold,
             "utilization_pct": pct(r.used_quantity, r.total_quantity), "status": r.stock_status}
            for r in resources
        ],
        "hospital_comparison": [
            {"hospital": c["hospital_name"], "active_patients": c["active_patients"],
             "critical_patients": c["critical_patients"],
             "beds_available": c["general_available"] + c["icu_available"],
             "icu_available": c["icu_available"], "doctors_available": c["doctors_available"],
             "nurses_available": c["nurses_available"], "ambulances_available": c["ambulances_available"],
             "general_utilization": c["general_utilization"], "icu_utilization": c["icu_utilization"]}
            for c in cap.values()
        ],
        "staff_availability": [
            {"hospital": c["hospital_name"],
             "doctors_available": c["doctors_available"], "doctors_busy": c["doctors_busy"],
             "doctors_off_duty": c["doctors_off_duty"], "nurses_available": c["nurses_available"],
             "nurses_busy": c["nurses_busy"], "nurses_off_duty": c["nurses_off_duty"]}
            for c in cap.values()
        ],
        "ambulance_availability": [
            {"hospital": c["hospital_name"], "available": c["ambulances_available"],
             "on_trip": c["ambulances_on_trip"], "maintenance": c["ambulances_maintenance"]}
            for c in cap.values()
        ],
        "shortages": [s.to_dict() for s in detect_shortages(db)],
        "allocation_history": allocation_history(db, limit=50),
    }


# ------------------------------ CSV export ------------------------------

def _rows_for(db: Session, dataset: str) -> tuple[list[str], list[list]]:
    if dataset == "patients":
        header = ["code", "name", "age", "gender", "condition", "severity", "emergency", "waiting_min",
                  "spo2", "heart_rate", "hospital", "required_bed", "bed", "status", "priority_score",
                  "priority_level"]
        rows = [[p.patient_code, p.full_name, p.age, p.gender, p.condition, p.severity, p.is_emergency,
                 p.waiting_time_minutes, p.spo2, p.heart_rate, p.hospital_name, p.required_bed_type,
                 p.bed_number, p.status, p.priority_score, p.priority_level]
                for p in db.scalars(select(Patient).order_by(Patient.id))]
    elif dataset == "hospitals":
        header = ["hospital", "type", "city", "active_patients", "general_total", "general_available",
                  "icu_total", "icu_available", "doctors_available", "nurses_available", "ambulances_available"]
        cap = compute_capacity(db)
        rows = []
        for h in db.scalars(select(Hospital).order_by(Hospital.id)):
            c = cap[h.id]
            rows.append([c["hospital_name"], h.hospital_type, h.city, c["active_patients"], c["general_total"],
                         c["general_available"], c["icu_total"], c["icu_available"], c["doctors_available"],
                         c["nurses_available"], c["ambulances_available"]])
    elif dataset == "beds":
        header = ["hospital", "bed_number", "type", "ward", "status", "patient_code", "patient_name", "assigned_at"]
        rows = [[b.hospital_name, b.bed_number, b.bed_type, b.ward, b.status, b.patient_code, b.patient_name,
                 b.assigned_at] for b in db.scalars(select(Bed).order_by(Bed.hospital_id, Bed.bed_number))]
    elif dataset == "resources":
        header = ["hospital", "resource", "category", "unit", "total", "available", "used", "threshold", "status"]
        rows = [[r.hospital_name, r.name, r.category, r.unit, r.total_quantity, r.available_quantity,
                 r.used_quantity, r.threshold, r.stock_status]
                for r in db.scalars(select(Resource).order_by(Resource.hospital_id, Resource.name))]
    elif dataset == "allocations":
        header = ["performed_at", "type", "action", "patient_code", "patient", "hospital", "item", "quantity", "notes"]
        rows = [[h["performed_at"], h["kind"], h["action"], h["patient_code"], h["patient"], h["hospital"],
                 h["item"], h["quantity"], h["notes"]] for h in allocation_history(db, limit=10000)]
    elif dataset == "alerts":
        header = ["created_at", "hospital", "type", "severity", "status", "title", "message", "resolved_at"]
        rows = [[a.created_at, a.hospital_name, a.alert_type, a.severity, a.status, a.title, a.message,
                 a.resolved_at] for a in db.scalars(select(Alert).order_by(Alert.created_at.desc()))]
    elif dataset == "shortages":
        header = ["hospital", "type", "severity", "title", "message"]
        rows = [[s.hospital_name, s.shortage_type, s.severity, s.title, s.message] for s in detect_shortages(db)]
    elif dataset == "ambulances":
        header = ["vehicle", "hospital", "type", "location", "status", "driver"]
        rows = [[a.vehicle_number, a.hospital_name, a.ambulance_type, a.current_location, a.status, a.driver_name]
                for a in db.scalars(select(Ambulance).order_by(Ambulance.hospital_id))]
    else:
        raise ServiceError(404, f"Unknown dataset '{dataset}'.")
    return header, rows


EXPORTABLE = ["patients", "hospitals", "beds", "resources", "allocations", "alerts", "shortages", "ambulances"]


def export_csv(db: Session, dataset: str) -> str:
    header, rows = _rows_for(db, dataset)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows(rows)
    return buffer.getvalue()
