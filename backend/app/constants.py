"""Single source of truth for allowed values, resource catalogue and
shortage-detection thresholds.

The same Literal types are used for:
  * PostgreSQL CHECK constraints (via ``sql_in``)
  * Pydantic request validation
  * Dropdown options served to the frontend (/api/meta/options)
"""
from typing import Literal, get_args

Gender = Literal["Male", "Female", "Other"]
Severity = Literal["Mild", "Moderate", "Severe", "Critical"]
PatientStatus = Literal["Waiting", "Admitted", "Discharged"]
RequiredBedType = Literal["None", "General", "ICU"]
BedType = Literal["General", "ICU"]
BedStatus = Literal["Available", "Occupied", "Maintenance"]
StaffStatus = Literal["Available", "Busy", "Off-Duty"]
Shift = Literal["Morning", "Evening", "Night"]
AmbulanceType = Literal["BLS", "ALS", "Patient Transport"]
AmbulanceStatus = Literal["Available", "On-Trip", "Maintenance"]
HospitalType = Literal["Government", "Private", "Trust"]
PriorityLevel = Literal["Critical", "High", "Medium", "Low"]
AlertSeverity = Literal["Critical", "Warning", "Info"]
AlertStatus = Literal["Active", "Acknowledged", "Resolved"]
AlertSource = Literal["AUTO", "MANUAL"]
AlertType = Literal[
    "ICU_SHORTAGE",
    "GENERAL_BED_SHORTAGE",
    "DOCTOR_SHORTAGE",
    "NURSE_SHORTAGE",
    "AMBULANCE_SHORTAGE",
    "RESOURCE_SHORTAGE",
    "MANUAL",
]
RequirementStatus = Literal["Pending", "Partially Allocated", "Fulfilled"]
AllocationAction = Literal["ALLOCATE", "RELEASE"]
RecommendationStatus = Literal["Proposed", "Accepted", "Rejected"]
NeedType = Literal["ICU Bed", "General Bed", "Resource"]


def values(literal_type) -> tuple[str, ...]:
    """Return the allowed values of a Literal type."""
    return get_args(literal_type)


def sql_in(column: str, literal_type) -> str:
    """Build a SQL CHECK expression such as: status IN ('A', 'B')."""
    allowed = ", ".join("'" + v + "'" for v in get_args(literal_type))
    return f"{column} IN ({allowed})"


# ---------------------------------------------------------------------------
# Medical resource catalogue. `reusable` resources (e.g. ventilators) return
# to stock when released; consumables (e.g. blood units) cannot be released.
# ---------------------------------------------------------------------------
RESOURCE_CATALOG: dict[str, dict] = {
    "Oxygen Cylinder": {"unit": "cylinders", "category": "Respiratory", "reusable": False},
    "Ventilator": {"unit": "units", "category": "Critical Care Equipment", "reusable": True},
    "Blood Unit (O+)": {"unit": "units", "category": "Blood Bank", "reusable": False},
    "Blood Unit (O-)": {"unit": "units", "category": "Blood Bank", "reusable": False},
    "Patient Monitor": {"unit": "units", "category": "Monitoring Equipment", "reusable": True},
    "Wheelchair": {"unit": "units", "category": "Mobility", "reusable": True},
    "Infusion Pump": {"unit": "units", "category": "Critical Care Equipment", "reusable": True},
    "Defibrillator": {"unit": "units", "category": "Emergency Equipment", "reusable": True},
}
ResourceName = Literal[
    "Oxygen Cylinder",
    "Ventilator",
    "Blood Unit (O+)",
    "Blood Unit (O-)",
    "Patient Monitor",
    "Wheelchair",
    "Infusion Pump",
    "Defibrillator",
]
assert set(get_args(ResourceName)) == set(RESOURCE_CATALOG), "catalogue mismatch"

# ---------------------------------------------------------------------------
# Shortage-detection thresholds (documented in docs/ and shown in the UI).
# ---------------------------------------------------------------------------
ICU_WARNING_AVAILABLE_RATIO = 0.15      # warn when <=15% of in-service ICU beds are free
GENERAL_WARNING_AVAILABLE_RATIO = 0.10  # warn when <=10% of in-service general beds are free
PATIENTS_PER_AVAILABLE_DOCTOR = 8       # max active patients per available doctor
PATIENTS_PER_AVAILABLE_NURSE = 4        # max active patients per available nurse
MIN_AVAILABLE_DOCTORS = 2               # minimum doctors that must be available on shift
MIN_AVAILABLE_NURSES = 3                # minimum nurses that must be available on shift

# Multi-hospital coordination
MAX_RECOMMENDATION_DISTANCE_KM = 50.0   # distance at which the distance score reaches 0
