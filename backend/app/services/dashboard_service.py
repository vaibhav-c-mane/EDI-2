"""Dashboard KPIs and chart data, all computed from live PostgreSQL data."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.constants import values, PriorityLevel
from app.models import Alert, Patient, Resource
from app.services.alert_service import open_alert_counts
from app.services.capacity import compute_capacity
from app.utils import pct


def dashboard_summary(db: Session) -> dict:
    cap = compute_capacity(db)
    rows = list(cap.values())

    def total(key: str) -> int:
        return sum(c[key] for c in rows)

    total_patients = db.scalar(select(func.count(Patient.id))) or 0
    priority_counts = dict(db.execute(
        select(Patient.priority_level, func.count(Patient.id))
        .where(Patient.status != "Discharged").group_by(Patient.priority_level)
    ).all())
    resources = db.scalars(select(Resource)).all()
    low_stock = sum(1 for r in resources if r.available_quantity <= r.threshold)
    alerts = open_alert_counts(db)

    resource_summary: dict[str, dict] = {}
    for r in resources:
        item = resource_summary.setdefault(r.name, {"resource": r.name, "unit": r.unit, "total": 0,
                                                    "available": 0, "used": 0})
        item["total"] += r.total_quantity
        item["available"] += r.available_quantity
        item["used"] += r.used_quantity
    for item in resource_summary.values():
        item["utilization_pct"] = pct(item["used"], item["total"])

    recent_alerts = db.scalars(
        select(Alert).where(Alert.status != "Resolved").order_by(Alert.created_at.desc()).limit(6)
    ).all()
    severity_rank = {"Critical": 0, "Warning": 1, "Info": 2}
    recent_alerts = sorted(recent_alerts, key=lambda a: severity_rank[a.severity])

    return {
        "kpis": {
            "total_hospitals": len(rows),
            "total_patients": total_patients,
            "active_patients": total("active_patients"),
            "waiting_patients": total("waiting_patients"),
            "critical_patients": total("critical_patients"),
            "high_priority_patients": total("high_priority_patients"),
            "general_beds_total": total("general_total"),
            "general_beds_available": total("general_available"),
            "icu_beds_total": total("icu_total"),
            "icu_beds_available": total("icu_available"),
            "doctors_total": total("doctors_total"),
            "doctors_available": total("doctors_available"),
            "nurses_total": total("nurses_total"),
            "nurses_available": total("nurses_available"),
            "ambulances_total": total("ambulances_total"),
            "ambulances_available": total("ambulances_available"),
            "open_alerts": alerts["total"],
            "critical_alerts": alerts["Critical"],
            "low_stock_resources": low_stock,
        },
        "priority_distribution": [
            {"level": level, "count": priority_counts.get(level, 0)} for level in values(PriorityLevel)
        ],
        "bed_utilization": [
            {
                "hospital": c["hospital_name"], "hospital_id": c["hospital_id"],
                "general_occupied": c["general_occupied"], "general_available": c["general_available"],
                "general_maintenance": c["general_maintenance"], "icu_occupied": c["icu_occupied"],
                "icu_available": c["icu_available"], "icu_maintenance": c["icu_maintenance"],
                "general_utilization": c["general_utilization"], "icu_utilization": c["icu_utilization"],
            } for c in rows
        ],
        "resource_summary": sorted(resource_summary.values(), key=lambda r: -r["utilization_pct"]),
        "hospital_comparison": [
            {
                "hospital": c["hospital_name"], "hospital_id": c["hospital_id"],
                "active_patients": c["active_patients"],
                "available_beds": c["general_available"] + c["icu_available"],
                "available_doctors": c["doctors_available"], "available_nurses": c["nurses_available"],
                "available_ambulances": c["ambulances_available"],
            } for c in rows
        ],
        "recent_alerts": [
            {"id": a.id, "hospital_name": a.hospital_name, "severity": a.severity, "title": a.title,
             "message": a.message, "status": a.status, "created_at": a.created_at}
            for a in recent_alerts
        ],
    }
