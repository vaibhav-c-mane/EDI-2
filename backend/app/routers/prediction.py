from fastapi import APIRouter, HTTPException

from app.services.prediction_service import PredictionUnavailable, forecast, forecast_real, research_results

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


@router.get("/research")
def get_research_results():
    """Evaluation results of the five research gaps (simulation findings, synthetic data)."""
    return research_results()
