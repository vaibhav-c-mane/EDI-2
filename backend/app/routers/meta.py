from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import constants as c
from app.config import settings
from app.database import get_db
from app.services.priority import SEVERITY_POINTS

router = APIRouter(prefix="/api", tags=["Meta"])


@router.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    hospitals = db.execute(text("SELECT COUNT(*) FROM hospitals")).scalar()
    return {"status": "ok", "database": "connected", "hospitals": hospitals, "version": settings.APP_VERSION}


@router.get("/meta/options")
def options():
    """Allowed values for every dropdown in the frontend (single source of truth)."""
    return {
        "genders": c.values(c.Gender),
        "severities": c.values(c.Severity),
        "patient_statuses": c.values(c.PatientStatus),
        "required_bed_types": c.values(c.RequiredBedType),
        "bed_types": c.values(c.BedType),
        "bed_statuses": c.values(c.BedStatus),
        "staff_statuses": c.values(c.StaffStatus),
        "shifts": c.values(c.Shift),
        "ambulance_types": c.values(c.AmbulanceType),
        "ambulance_statuses": c.values(c.AmbulanceStatus),
        "hospital_types": c.values(c.HospitalType),
        "priority_levels": c.values(c.PriorityLevel),
        "alert_severities": c.values(c.AlertSeverity),
        "alert_statuses": c.values(c.AlertStatus),
        "alert_types": c.values(c.AlertType),
        "requirement_statuses": c.values(c.RequirementStatus),
        "need_types": c.values(c.NeedType),
        "resource_catalog": [{"name": k, **v} for k, v in c.RESOURCE_CATALOG.items()],
        "priority_method": {
            "severity_points": SEVERITY_POINTS,
            "emergency_points": 15,
            "levels": {"Critical": ">= 70", "High": "50-69", "Medium": "30-49", "Low": "< 30"},
        },
        "shortage_thresholds": {
            "icu_warning_available_ratio": c.ICU_WARNING_AVAILABLE_RATIO,
            "general_warning_available_ratio": c.GENERAL_WARNING_AVAILABLE_RATIO,
            "patients_per_available_doctor": c.PATIENTS_PER_AVAILABLE_DOCTOR,
            "patients_per_available_nurse": c.PATIENTS_PER_AVAILABLE_NURSE,
            "min_available_doctors": c.MIN_AVAILABLE_DOCTORS,
            "min_available_nurses": c.MIN_AVAILABLE_NURSES,
        },
    }
