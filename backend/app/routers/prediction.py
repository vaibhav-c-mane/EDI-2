from fastapi import APIRouter

from app.services.prediction_demo import prediction_demo

router = APIRouter(prefix="/api/prediction", tags=["Prediction (Phase 2 Prototype)"])


@router.get("/demo")
def demo():
    """Fixed DEMONSTRATION values - no ML model is trained in the mid-semester phase."""
    return prediction_demo()
