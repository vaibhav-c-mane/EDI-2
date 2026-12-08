"""Dashboard KPIs and chart data, all computed from live PostgreSQL data."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.constants import values, PriorityLevel
from app.models import Alert, DailyCensus, Patient, Resource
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
        **_overview_extras(db, rows),
        "recent_alerts": [
            {"id": a.id, "hospital_name": a.hospital_name, "severity": a.severity, "title": a.title,
             "message": a.message, "status": a.status, "created_at": a.created_at}
            for a in recent_alerts
        ],
    }


def _overview_extras(db: Session, rows: list[dict]) -> dict:
    """Extra live figures for the redesigned dashboard (all read from PostgreSQL).

    patient_status      patients per status (Waiting / Admitted / Discharged), network and per hospital
    care                share of critical + high priority patients that already hold a bed
    doctors             on-duty doctors (Available + Busy) vs off-duty
    conditions          active patients grouped by recorded condition and severity
    hospital_performance per-hospital occupancy, active patients and average wait of waiting patients
    census_trend        network totals from the daily_census table (one point per day)
    """
    status_rows = db.execute(
        select(Patient.hospital_id, Patient.status, func.count(Patient.id)).group_by(Patient.hospital_id, Patient.status)
    ).all()
    status_total = {"Waiting": 0, "Admitted": 0, "Discharged": 0}
    status_by_hospital: dict[int, dict] = {}
    for hospital_id, status, count in status_rows:
        status_total[status] = status_total.get(status, 0) + count
        status_by_hospital.setdefault(hospital_id, {"Waiting": 0, "Admitted": 0, "Discharged": 0})[status] = count

    priority_rows = db.execute(
        select(Patient.status, func.count(Patient.id))
        .where(Patient.priority_level.in_(["Critical", "High"]), Patient.status != "Discharged")
        .group_by(Patient.status)
    ).all()
    priority_status = dict(priority_rows)
    priority_active = sum(priority_status.values())

    wait_rows = dict(db.execute(
        select(Patient.hospital_id, func.avg(Patient.waiting_time_minutes))
        .where(Patient.status == "Waiting").group_by(Patient.hospital_id)
    ).all())
    network_wait = db.scalar(select(func.avg(Patient.waiting_time_minutes)).where(Patient.status == "Waiting"))

    condition_rows = db.execute(
        select(Patient.condition, Patient.severity, func.count(Patient.id))
        .where(Patient.status != "Discharged").group_by(Patient.condition, Patient.severity)
        .order_by(func.count(Patient.id).desc(), Patient.condition)
    ).all()

    census_rows = db.execute(
        select(
            DailyCensus.census_date,
            func.sum(DailyCensus.general_occupied + DailyCensus.icu_occupied),
            func.sum(DailyCensus.general_capacity + DailyCensus.icu_capacity),
            func.sum(DailyCensus.general_waiting + DailyCensus.icu_waiting),
            func.sum(DailyCensus.new_arrivals),
        ).group_by(DailyCensus.census_date).order_by(DailyCensus.census_date.desc()).limit(180)
    ).all()

    def in_service(c: dict) -> int:
        return c["general_total"] + c["icu_total"] - c["general_maintenance"] - c["icu_maintenance"]

    occupied = sum(c["general_occupied"] + c["icu_occupied"] for c in rows)
    beds_in_service = sum(in_service(c) for c in rows)
    doctors_total = sum(c["doctors_total"] for c in rows)
    doctors_off = sum(c["doctors_off_duty"] for c in rows)

    return {
        "patient_status": status_total,
        "care": {
            "priority_active": priority_active,
            "priority_admitted": priority_status.get("Admitted", 0),
            "priority_coverage_pct": pct(priority_status.get("Admitted", 0), priority_active),
            "bed_occupied": occupied,
            "beds_in_service": beds_in_service,
            "bed_utilization_pct": pct(occupied, beds_in_service),
            "avg_wait_minutes": round(float(network_wait or 0)),
        },
        "doctors": {
            "total": doctors_total,
            "on_duty": doctors_total - doctors_off,
            "available": sum(c["doctors_available"] for c in rows),
            "busy": sum(c["doctors_busy"] for c in rows),
            "off_duty": doctors_off,
        },
        "conditions": [
            {"condition": cond, "severity": sev, "count": n} for cond, sev, n in condition_rows
        ],
        "hospital_performance": [
            {
                "hospital": c["hospital_name"], "hospital_id": c["hospital_id"],
                "occupancy_pct": pct(c["general_occupied"] + c["icu_occupied"], in_service(c)),
                "occupied": c["general_occupied"] + c["icu_occupied"], "beds_in_service": in_service(c),
                "active_patients": c["active_patients"], "waiting_patients": c["waiting_patients"],
                "avg_wait_minutes": round(float(wait_rows.get(c["hospital_id"]) or 0)),
                "doctors_available": c["doctors_available"],
                "status": status_by_hospital.get(c["hospital_id"], {"Waiting": 0, "Admitted": 0, "Discharged": 0}),
            } for c in rows
        ],
        "census_trend": [
            {"date": d.isoformat(), "occupied": int(o or 0), "capacity": int(cap or 0),
             "waiting": int(w or 0), "new_arrivals": int(a or 0)}
            for d, o, cap, w, a in reversed(census_rows)
        ],
    }
