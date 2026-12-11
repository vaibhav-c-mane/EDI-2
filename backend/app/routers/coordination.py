from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.constants import NeedType, RecommendationStatus, ResourceName
from app.database import get_db
from app.models import TransferRecommendation
from app.schemas.coordination import (
    PatientCoordinationOut, PatientNeedingSupport, RecommendationCreate, RecommendationDecisionIn,
    RecommendationOut, SearchResultOut, TransferIn,
)
from app.services import coordination_service

router = APIRouter(prefix="/api/coordination", tags=["Multi-Hospital Coordination"])


@router.get("/patients-needing-support", response_model=list[PatientNeedingSupport])
def patients_needing_support(db: Session = Depends(get_db)):
    return coordination_service.patients_needing_support(db)


@router.get("/patients/{patient_id}", response_model=PatientCoordinationOut)
def patient_coordination(patient_id: int, db: Session = Depends(get_db)):
    return coordination_service.patient_coordination(db, patient_id)


@router.get("/search", response_model=SearchResultOut)
def search(hospital_id: int, need_type: NeedType, resource_name: Optional[ResourceName] = None,
           quantity: int = Query(default=1, ge=1, le=1000), db: Session = Depends(get_db)):
    return coordination_service.search_capacity(db, hospital_id, need_type, resource_name, quantity)


@router.get("/recommendations", response_model=list[RecommendationOut])
def list_recommendations(status: Optional[RecommendationStatus] = None, patient_id: Optional[int] = None,
                         db: Session = Depends(get_db)):
    stmt = select(TransferRecommendation).order_by(TransferRecommendation.created_at.desc())
    if status:
        stmt = stmt.where(TransferRecommendation.status == status)
    if patient_id is not None:
        stmt = stmt.where(TransferRecommendation.patient_id == patient_id)
    return [RecommendationOut.model_validate(r) for r in db.scalars(stmt)]


@router.post("/recommendations", response_model=RecommendationOut, status_code=201)
def save_recommendation(payload: RecommendationCreate, db: Session = Depends(get_db)):
    rec = coordination_service.save_recommendation(db, payload.patient_id, payload.to_hospital_id,
                                                   payload.need_type, payload.resource_name, payload.quantity)
    return RecommendationOut.model_validate(rec)


@router.patch("/recommendations/{rec_id}", response_model=RecommendationOut)
def decide(rec_id: int, payload: RecommendationDecisionIn, db: Session = Depends(get_db)):
    """Record the administrator's decision. Does NOT transfer the patient."""
    return RecommendationOut.model_validate(
        coordination_service.decide_recommendation(db, rec_id, payload.status, payload.note))


@router.post("/transfer")
def transfer(payload: TransferIn, db: Session = Depends(get_db)):
    """Carry out a transfer that a staff member has confirmed: move the patient, free the old
    bed, allocate a bed at the target and record the recommendation as Accepted."""
    return coordination_service.transfer_patient(db, payload.patient_id, payload.to_hospital_id,
                                                 payload.recommendation_id, payload.notes)
