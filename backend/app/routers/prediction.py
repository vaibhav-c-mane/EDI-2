from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db

from app.services.prediction_service import (
    PredictionUnavailable, forecast, forecast_live, forecast_real, research_results,
)

router = APIRouter(prefix="/api/prediction", tags=["Prediction & research results"])


@router.get("")
def get_forecast():
    """7-day bed-demand forecast per hospital from the trained censoring-aware model."""
    try:
        return forecast()
    except PredictionUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/real")
def get_real_forecast():
    """7-day forecast for 21 Italian regions from the model trained on REAL hospital data."""
    try:
        return forecast_real()
    except PredictionUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/live")
def get_live_forecast(db: Session = Depends(get_db)):
    """7-day forecast for the app's OWN hospitals: the real-data model run on the daily bed census
    of the PostgreSQL database (today's row is snapshotted from the beds/patients tables)."""
    try:
        return forecast_live(db)
    except PredictionUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/research")
def get_research_results():
    """Evaluation results of the five research gaps (simulation findings, synthetic data)."""
    return research_results()
