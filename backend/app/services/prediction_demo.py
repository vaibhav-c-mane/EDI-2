"""Prediction Module - Phase 2 PROTOTYPE.

IMPORTANT: every number returned here is fixed DEMONSTRATION data typed in by
hand. No machine-learning model is trained or executed in the mid-semester
build. The real forecasting model will be trained and integrated during the
End-Semester phase (see docs/).
"""

DISCLAIMER = ("Actual ML model will be trained and integrated during the End-Semester phase. "
              "Current values are demonstration data.")

_DAYS = ["Day +1", "Day +2", "Day +3", "Day +4", "Day +5", "Day +6", "Day +7"]


def prediction_demo() -> dict:
    return {
        "is_demo": True,
        "module": "Prediction Module - Phase 2 Prototype",
        "disclaimer": DISCLAIMER,
        "horizon_days": 7,
        "general_bed_demand": [
            {"day": d, "demand": v} for d, v in zip(_DAYS, [52, 55, 58, 54, 60, 63, 61])
        ],
        "icu_demand": [
            {"day": d, "demand": v} for d, v in zip(_DAYS, [17, 18, 20, 19, 21, 22, 20])
        ],
        "expected_admissions": [
            {"day": d, "admissions": v} for d, v in zip(_DAYS, [24, 27, 25, 29, 31, 26, 23])
        ],
        "resource_demand_trends": [
            {"day": d, "oxygen_cylinders": o, "ventilators": v, "blood_units": b}
            for d, o, v, b in zip(
                _DAYS, [48, 51, 55, 53, 58, 60, 57], [21, 22, 24, 23, 25, 26, 24], [30, 28, 33, 35, 31, 34, 36]
            )
        ],
        "planned_approach": {
            "candidate_models": ["Seasonal baseline (moving average)", "ARIMA / SARIMA",
                                 "Gradient-boosted regression (e.g. XGBoost) on lag features",
                                 "LSTM (if enough history is available)"],
            "planned_features": ["Daily admissions history", "Bed occupancy history",
                                 "Day-of-week and seasonal indicators", "Severity mix of arrivals",
                                 "Resource consumption history"],
            "evaluation_metrics": ["MAE", "RMSE", "MAPE"],
            "data_source": "Historical records accumulated in this system's PostgreSQL database "
                           "(synthetic/fictional data for the academic project).",
        },
    }
