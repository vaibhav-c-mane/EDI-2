"""Import every model so Base.metadata knows all tables."""
from app.models.activity import ActivityLog
from app.models.alert import Alert
from app.models.ambulance import Ambulance
from app.models.bed import Bed, BedAllocationLog
from app.models.census import DailyCensus
from app.models.hospital import Hospital
from app.models.patient import Patient
from app.models.resource import PatientResourceRequirement, Resource, ResourceAllocation
from app.models.staff import Doctor, Nurse
from app.models.transfer import TransferRecommendation
from app.models.user import User

__all__ = [
    "ActivityLog", "Alert", "Ambulance", "Bed", "BedAllocationLog", "DailyCensus", "Doctor", "Hospital", "Nurse",
    "Patient", "PatientResourceRequirement", "Resource", "ResourceAllocation",
    "TransferRecommendation", "User",
]
