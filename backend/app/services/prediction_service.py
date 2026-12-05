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
    real = _read("real_gap1_gap2_metrics.json")
    if real:
        rows = []
        for q, sc in real["scenarios"].items():
            for subset in ("all", "capped_days"):
                d = sc["mean_over_folds"][subset]
                rows.append({"capacity_quantile": float(q), "subset": subset, "n": d["n"],
                             **{m: d[m]["MASE"] for m in ("persistence", "lgbm_occ", "tobit", "lgbm_tobit")}})
        alerts = []
        for k, e in real["gap2_alerts_q0.75"]["by_window"].items():
            for name, r in (("Conformal, censoring-aware", e["lgbm_tobit"]["tau_0.5"]),
                            ("Conformal, naive model", e["lgbm_occ"]["tau_0.5"]),
                            ("Current fixed threshold", e["fixed_threshold_rule"])):
                alerts.append({"window": k.replace("within_", "").replace("d", " d"), "method": name,
                               "precision": r["precision"], "recall": r["recall"], "F1": r["F1"],
                               "false_alarms": r["false_alarms"]})
        g3r = _read("real_gap3_metrics.json")
        out["real"] = {"gap3_total": g3r["total"] if g3r else None, "description": real["description"], "series": real["series"], "days": real["days"],
                       "folds": real["folds"], "mase": rows, "alerts": alerts,
                       "coverage": real["gap2_alerts_q0.75"]["coverage_90"]}
    return out


# ---------------------------------------------------------------------------
# Real-data model (Italian regional daily hospital occupancy, CC-BY-4.0)
# ---------------------------------------------------------------------------
REAL_DATA_PATH = ROOT / "data" / "real_italy_regional_hospital_daily.csv"
REAL_NOTICE = ("Model trained on REAL official daily hospital occupancy of 21 Italian regions "
               "(Protezione Civile, CC-BY-4.0, up to 2022-12-31). Capacity is a planning scenario "
               "(75th percentile of each region's occupancy); forecasts are of demand vs that capacity.")


@lru_cache(maxsize=1)
def _real_bundle():
    import pandas as pd

    from app.ml.real_features import build
    try:
        models = joblib.load(ARTIFACTS / "real_italy_models.joblib")
        residuals = json.loads((ARTIFACTS / "real_italy_residuals.json").read_text())
        raw = pd.read_csv(REAL_DATA_PATH, parse_dates=["date"])
    except FileNotFoundError as exc:
        raise PredictionUnavailable(
            f"Real-data artifacts missing ({exc.filename}). Run research/real_data_censored_forecast.py.") from exc
    rows = build(raw, models["capacity_quantile"], require_target=False)
    rows = rows[rows.date == rows.date.max()]
    # last 60 days of REAL recorded occupancy per region and ward (for the history line)
    recent = raw[raw.date > raw.date.max() - pd.Timedelta(days=60)]
    history = {}
    for r in recent.itertuples():
        for ward, col in (("general", "general_ward_occupied"), ("icu", "icu_occupied")):
            history.setdefault((int(r.region_id), ward), []).append(
                {"date": r.date.date().isoformat(), "occupied": int(getattr(r, col))})
    return models, residuals, rows, history


def _real_forecast_series(models, residuals, rows, history) -> dict:
    """Run the real-data model on the latest feature rows and shape the per-series output."""
    m, X = models["models"], rows[models["features"]].values
    cap, base = rows.cap.values, rows.u_t.values
    rows = rows.assign(demand=(m["lgbm_tobit"].predict(X) + base) * cap,
                       naive=(m["lgbm_occ"].predict(X) + base) * cap,
                       sigma=m["tobit"].predict_sigma(rows[models["sigma_cols"]].values) * cap)
    out = {}
    for (rid, ward), g in rows.groupby(["region_id", "ward"]):
        g = g.sort_values("h")
        c = float(g.cap.iloc[0])
        days, probs = [], []
        for r in g.itertuples():
            draws = r.demand + r.sigma * np.asarray(residuals.get(f"{ward}|{int(r.h)}", [0.0]))
            p = float((draws > c + 0.5).mean())
            lo, hi = np.quantile(draws, [0.10, 0.90])
            probs.append(p)
            days.append({"day": f"Day +{int(r.h)}", "date": r.target_date.date().isoformat(),
                         "demand": round(float(max(r.demand, 0)), 1),
                         "naive_occupancy_forecast": round(float(max(r.naive, 0)), 1),
                         "interval_80": [round(float(max(lo, 0)), 1), round(float(max(hi, 0)), 1)], "p_shortage": round(p, 3),
                         "sigma": round(float(r.sigma), 3)})
        within = {str(k): {"probability": round(float(1 - np.prod(1 - np.array(probs[:k]))), 3), "tau": 0.5}
                  for k in (1, 3, 7)}
        for v in within.values():
            v["alert"] = v["probability"] >= v["tau"]
        h = out.setdefault(int(rid), {"hospital_id": int(rid), "hospital_name": g.region.iloc[0], "wards": {}})
        h["wards"][ward] = {"capacity": int(c), "occupied_today": int(g.occ_obs_t.iloc[0]), "forecast": days,
                            "p_shortage_within_days": within, "history": history.get((int(rid), ward), [])}
    return out


def _real_accuracy() -> dict:
    rep = _read("real_gap1_gap2_metrics.json") or {}
    acc = rep.get("scenarios", {}).get("0.75", {}).get("mean_over_folds", {})
    return {k: {mm: v[mm]["MASE"] for mm in ("persistence", "lgbm_occ", "lgbm_tobit")}
            for k, v in acc.items() if k in ("all", "capped_days")}


def forecast_real() -> dict:
    models, residuals, rows, history = _real_bundle()
    out = _real_forecast_series(models, residuals, rows, history)
    return {"is_demo": False, "dataset": "real_italy", "module": "Prediction Module - real-data model",
            "notice": REAL_NOTICE, "model": "lgbm_tobit", "trained_on_days": f"2020-09-01 to {models['trained_until']}",
            "data_as_of": rows.date.max().date().isoformat(), "horizon_days": 7, "hospitals": list(out.values()),
            "test_accuracy": _real_accuracy()}


# ---------------------------------------------------------------------------
# The real-data model applied to the app's OWN hospitals (live PostgreSQL data)
# ---------------------------------------------------------------------------
LIVE_NOTICE = ("Forecast for the hospitals in this app, made by the model trained on REAL Italian hospital "
               "occupancy. Input = the daily bed census of the app database: today's row is read live from the "
               "beds and patients tables (demand = occupied beds + waiting patients), capacity = in-service beds. "
               "The model uses only scale-free inputs (bed utilisation, its lags, growth of new arrivals, calendar), "
               "so it transfers from regions to single hospitals; new arrivals stand in for the new-case counts "
               "it was trained with.")


def _real_models():
    models, residuals, _, _ = _real_bundle()
    return models, residuals


def forecast_live(db) -> dict:
    """Run the real-data model on the daily census of the app's own hospitals."""
    import pandas as pd
    from sqlalchemy import select

    from app.ml.real_features import build
    from app.models import DailyCensus, Hospital
    from app.services.census_service import ensure_history, record_today, today

    models, residuals = _real_models()
    record_today(db)
    seeded_added = ensure_history(db)
    names = dict(db.execute(select(Hospital.id, Hospital.name)).all())
    recs = db.scalars(select(DailyCensus).order_by(DailyCensus.hospital_id, DailyCensus.census_date)).all()
    if not recs:
        raise PredictionUnavailable("No hospitals in the database yet. Add a hospital and beds first.")
    df = pd.DataFrame([{
        "region_id": r.hospital_id, "region": names.get(r.hospital_id, f"Hospital {r.hospital_id}"),
        "date": pd.Timestamp(r.census_date), "source": r.source,
        "general_ward_occupied": r.general_occupied + r.general_waiting,
        "icu_occupied": r.icu_occupied + r.icu_waiting, "new_cases": r.new_arrivals,
        "general_capacity": r.general_capacity, "icu_capacity": r.icu_capacity,
    } for r in recs])
    end = pd.Timestamp(today())
    frames, caps = [], {}
    for hid, g in df.groupby("region_id"):
        g = g.set_index("date").sort_index()
        g = g[~g.index.duplicated(keep="last")].reindex(pd.date_range(g.index.min(), end, freq="D")).ffill()
        g.index.name = "date"
        g = g.reset_index()
        last = g.iloc[-1]
        if last.general_capacity <= 0 and last.icu_capacity <= 0:
            continue
        caps[hid] = {"general": max(1, int(last.general_capacity)), "icu": max(1, int(last.icu_capacity))}
        frames.append(g)
    raw = pd.concat(frames, ignore_index=True)
    raw["region_id"] = raw.region_id.astype(int)
    rows = build(raw, models["capacity_quantile"], require_target=False, caps_by_series=caps)
    rows = rows[rows.date == end]
    if rows.empty:
        raise PredictionUnavailable("Not enough daily census history yet (needs at least 21 days).")
    recent = raw[raw.date > end - pd.Timedelta(days=60)]
    history = {}
    for r in recent.itertuples():
        for ward, col in (("general", "general_ward_occupied"), ("icu", "icu_occupied")):
            history.setdefault((int(r.region_id), ward), []).append(
                {"date": r.date.date().isoformat(), "occupied": int(getattr(r, col)), "source": r.source})
    out = _real_forecast_series(models, residuals, rows, history)
    live_days = int((df.source == "live").groupby(df.date).any().sum())
    first_live = df[df.source == "live"].date.min()
    return {"is_demo": False, "dataset": "live", "module": "Prediction Module - real-data model on live app data",
            "notice": LIVE_NOTICE, "model": "lgbm_tobit (trained on real Italian data)",
            "trained_on_days": f"2020-09-01 to {models['trained_until']}",
            "data_as_of": end.date().isoformat(), "horizon_days": 7, "hospitals": list(out.values()),
            "census": {"live_days": live_days,
                       "first_live_date": first_live.date().isoformat() if pd.notna(first_live) else None,
                       "seeded_days": int((df.source == "seeded").groupby(df.date).any().sum()),
                       "seeded_rows_added_now": seeded_added},
            "test_accuracy": _real_accuracy()}
