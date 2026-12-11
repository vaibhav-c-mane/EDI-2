from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

from app.constants import NeedType, ResourceName
from app.schemas.common import ORMModel


class CandidateOut(BaseModel):
    hospital_id: int
    hospital_name: str
    distance_km: float
    available: int
    reserved_for_own_patients: int
    spare_capacity: int
    utilization_pct: float
    score: float
    score_breakdown: dict
    reasons: list[str]
    boomerang_risk: Optional[float] = None
    lookahead_days: list[dict] = []


class NeedOut(BaseModel):
    need_type: str
    need_detail: str
    quantity: int
    local_available: int
    local_shortage: bool
    message: str
    requirement_id: Optional[int] = None
    candidates: list[CandidateOut]


class PatientCoordinationOut(BaseModel):
    patient_id: int
    patient_code: Optional[str]
    patient_name: str
    priority_level: str
    hospital_id: int
    hospital_name: str
    needs: list[NeedOut]
    notice: str


class SearchResultOut(BaseModel):
    source_hospital_id: int
    source_hospital_name: str
    need_type: str
    need_detail: str
    quantity: int
    local_available: int
    local_shortage: bool
    candidates: list[CandidateOut]
    notice: str


class PatientNeedingSupport(BaseModel):
    patient_id: int
    patient_code: Optional[str]
    patient_name: str
    priority_level: str
    priority_score: int
    hospital_id: int
    hospital_name: str
    unmet_needs: list[str]
    local_shortage: bool


class RecommendationCreate(BaseModel):
    patient_id: int
    to_hospital_id: int
    need_type: NeedType
    resource_name: Optional[ResourceName] = None  # required when need_type == "Resource"
    quantity: int = Field(default=1, gt=0, le=1000)


class RecommendationDecisionIn(BaseModel):
    status: Literal["Accepted", "Rejected"]
    note: Optional[str] = Field(default=None, max_length=1000)


class RecommendationOut(ORMModel):
    id: int
    patient_id: int
    patient_name: Optional[str]
    from_hospital_id: int
    from_hospital_name: Optional[str]
    to_hospital_id: int
    to_hospital_name: Optional[str]
    need_type: str
    need_detail: str
    quantity: int
    score: float
    distance_km: float
    reasons: list[str]
    status: str
    decision_note: Optional[str]
    created_at: datetime
    decided_at: Optional[datetime]
    transferred: bool = False


class TransferIn(BaseModel):
    patient_id: int
    to_hospital_id: int
    recommendation_id: Optional[int] = None
    notes: Optional[str] = Field(default=None, max_length=300)
