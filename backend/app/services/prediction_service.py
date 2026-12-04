"""Prediction Module (End-Semester / Phase 2) - serves the trained model.

Forecasts general and ICU bed DEMAND for the next 7 days for every hospital with
the censoring-aware model selected in research/gap1_censored_forecast.py, plus:
  * 80% prediction intervals and P(demand > capacity) from conformal residuals
    (research/gap2_conformal_alerts.py),
  * P(shortage within 1 / 3 / 7 days) and an alert flag at the calibrated threshold.

History comes from the daily operations dataset (synthetic, see data/). Results
are simulation findings on synthetic data, not clinical guidance.
"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np

from app.ml.features import WARDS, latest_origin_rows, load

ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS = Path(__file__).resolve().parents[1] / "ml" / "artifacts"
RESULTS = ROOT / "research" / "results"
DATA_PATH = Path(os.getenv("FORECAST_DATA_PATH", ROOT / "data" / "hospital_daily_operations_synthetic.csv"))
NOTICE = ("Forecasts from a model trained on SYNTHETIC data (academic project). Decision support only; "
          "all allocation and transfer decisions remain with authorised staff.")


class PredictionUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=1)
def _bundle():
    try:
        models = joblib.load(ARTIFACTS / "demand_models.joblib")
        conf = json.loads((ARTIFACTS / "conformal_residuals.json").read_text())
        raw = load(DATA_PATH)
    except FileNotFoundError as exc:
        raise PredictionUnavailable(
            f"Model artifacts or data missing ({exc.filename}). Run research/run_all.py first.") from exc
    return models, conf, raw


def _predict(models, rows):
    m = models["models"]
    X = rows[models["features"]].values
    sel = models["selected"]
    base = rows["occ_t"].values
    demand = m[sel].predict(X) + (base if sel.startswith("lgbm") else 0)
    naive = m["lgbm_occ"].predict(X) + base
    sigma = m["tobit"].predict_sigma(rows[models["sigma_cols"]].values)
    return demand, naive, sigma


def forecast() -> dict:
    models, conf, raw = _bundle()
    rows = latest_origin_rows(raw)
    demand, naive, sigma = _predict(models, rows)
    rows = rows.assign(demand=demand, naive=naive, sigma=sigma)
    names = raw.groupby("hospital_id")["hospital_name"].first().to_dict()
    taus = {int(k): v for k, v in conf["taus"].items()}
    hospitals, totals = {}, {}
    for (hid, ward), g in rows.groupby(["hospital_id", "ward"]):
        g = g.sort_values("h")
        cap = float(g.cap.iloc[0])
        days, probs = [], []
        for r in g.itertuples():
            res = np.asarray(conf["residuals"].get(f"{ward}|{int(r.h)}", [0.0]))
            draws = r.demand + r.sigma * res
            p = float((draws > cap + 0.5).mean())
            lo, hi = np.quantile(draws, [0.10, 0.90])
            probs.append(p)
            days.append({"day": f"Day +{int(r.h)}", "date": r.target_date.date().isoformat(),
                         "demand": round(float(r.demand), 1), "naive_occupancy_forecast": round(float(r.naive), 1),
                         "interval_80": [round(float(max(lo, 0)), 1), round(float(hi), 1)],
                         "p_shortage": round(p, 3)})
            t = totals.setdefault(ward, {})
            t[int(r.h)] = t.get(int(r.h), 0.0) + float(r.demand)
        within = {}
        for k in (1, 3, 7):
            pk = np.array(probs[:k])
            prob = 1 - np.prod(1 - pk) if conf["combine"] == "product" else pk.max()
            within[str(k)] = {"probability": round(float(prob), 3), "tau": taus[k], "alert": bool(prob >= taus[k])}
        h = hospitals.setdefault(int(hid), {"hospital_id": int(hid), "hospital_name": names[hid], "wards": {}})
        h["wards"][ward] = {"capacity": int(cap), "occupied_today": int(g.occ_t.iloc[0]), "forecast": days,
                            "p_shortage_within_days": within}
    gap1 = _read("gap1_metrics.json") or {}
    test = gap1.get("test", {}).get("all_horizons", {})
    return {
        "is_demo": False,
        "module": "Prediction Module - censoring-aware demand forecasting",
        "notice": NOTICE,
        "model": models["selected"],
        "trained_on_days": models["trained_on_days"],
        "data_as_of": raw["date"].max().date().isoformat(),
        "horizon_days": 7,
        "general_bed_demand": [{"day": f"Day +{h}", "demand": round(v, 1)} for h, v in sorted(totals["general"].items())],
        "icu_demand": [{"day": f"Day +{h}", "demand": round(v, 1)} for h, v in sorted(totals["icu"].items())],
        "hospitals": list(hospitals.values()),
        "test_accuracy": {k: {m: v[m]["MASE"] for m in ("persistence", "lgbm_occ", "lgbm_tobit")}
                          for k, v in test.items() if k in ("all", "capped_days")},
    }


def _read(name):
    p = RESULTS / name
    return json.loads(p.read_text()) if p.exists() else None


def research_results() -> dict:
    """Compact summary of the five research gaps for the Research Results page."""
    out = {"notice": "Simulation findings on synthetic data (5 hospitals x 600 days). "
                     "Train days 1-420, validation 421-510, test 511-600."}
    g1 = _read("gap1_metrics.json")
    if g1:
        t = g1["test"]["all_horizons"]
        out["gap1"] = {"selected_model": g1["selected_model"], "models": [
            {"model": m, **{f"{s}_MASE": t[s][m]["MASE"] for s in ("all", "capped_days", "shortage_days")},
             "capped_bias": t["capped_days"][m]["bias"]} for m in t["all"] if m != "n"],
            "n_capped_test_rows": t["capped_days"]["n"]}
    g2 = _read("gap2_metrics.json")
    if g2:
        rows = []
        for model in ("lgbm_tobit", "lgbm_occ"):
            for k in (1, 3, 7):
                t = g2[model]["test"][f"within_{k}d"]
                for meth in ("conformal_alert", "fixed_threshold_rule"):
                    if model == "lgbm_occ" and meth == "fixed_threshold_rule":
                        continue
                    rows.append({"forecast": model, "window_days": k, "method": meth,
                                 "precision": t[meth]["precision"], "recall": t[meth]["recall"],
                                 "F1": t[meth]["F1"], "false_alarms": t[meth]["false_alarms"],
                                 "brier": t["brier_conformal"] if meth == "conformal_alert" else None})
        out["gap2"] = {"rows": rows, "coverage": g2["lgbm_tobit"]["interval_coverage_test"]}
    g3 = _read("gap3_metrics.json")
    if g3:
        out["gap3"] = {"total": g3["total"]}
    g4 = _read("gap4_metrics.json")
    if g4:
        rows = []
        for load_, by_d in g4["per_90_days_mean_ci"].items():
            for d, by_p in by_d.items():
                row = {"load": load_, "delay_h": int(d.split("_")[1][:-1])}
                for pol, met in by_p.items():
                    row[pol] = met["over_capacity_arrivals"]["mean"]
                rows.append(row)
        out["gap4"] = {"rows": sorted(rows, key=lambda r: (r["load"], r["delay_h"])), "seeds": g4["settings"]["seeds"]}
    g5 = _read("gap5_metrics.json")
    if g5:
        out["gap5"] = {"total": g5["total"]}
    return out
