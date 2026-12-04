"""Gap 2 - Calibrated shortage alerts with adaptive conformal prediction.

Question: can we replace the fixed "<=10% / <=15% beds free" warning rule with a
calibrated probability that demand exceeds capacity within 1, 3 or 7 days?

Method
  * Point forecasts for horizons h=1..7 come from Gap 1 (censoring-aware LightGBM,
    and the naive occupancy-trained LightGBM for comparison).
  * Conformal predictive distribution: residuals r = (demand - forecast)/sigma
    pooled per ward and horizon over a rolling window of the last W days whose
    outcome is already known (assumption: whether patients waited/were turned
    away is logged, so the shortage outcome is known after the day ends).
    P(D_{t+h} > cap) = share of calibration residuals for which forecast + sigma*r > cap.
  * Adaptive Conformal Inference (Gibbs & Candes 2021) for 90% intervals:
    alpha_{t+1} = alpha_t + gamma*(alpha - miss_t); compared to static split conformal.
  * P(shortage within k days) = 1 - prod_j (1 - P_j) or max_j P_j (picked on validation by Brier).
  * Alert when P >= tau, tau chosen on validation to maximise F1.
Baseline: current rule from app/constants.py (warn when free beds <= 10% general / 15% ICU).
Run: python research/gap2_conformal_alerts.py  (after gap1)
"""
import numpy as np
import pandas as pd

import json

from _common import ARTIFACTS, RESULTS, save_json
from app.ml.features import VAL_END

WINDOW, MIN_CAL, TARGET_ALPHA, GAMMA = 60, 15, 0.10, 0.01
WINDOWS = (1, 3, 7)
WARN_RATIO = {"general": 0.10, "icu": 0.15}   # current fixed thresholds


def conformal_probs(pred: pd.DataFrame, model: str) -> pd.DataFrame:
    """Add P(demand > cap) per row using only residuals already observed at origin day."""
    p = pred.copy()
    p["r"] = (p.y_demand - p[model]) / p.tobit_sigma
    p["prob"] = np.nan
    p["lo_aci"] = p["hi_aci"] = p["lo_static"] = p["hi_static"] = np.nan
    for (ward, h), g in p.groupby(["ward", "h"]):
        g = g.sort_values("day")
        r_all, td_all = g.r.values, g.target_day.values
        static = g[g.target_day <= VAL_END].r.values
        alpha_t = TARGET_ALPHA
        for day, gd in g.groupby("day", sort=True):
            mask = (td_all <= day) & (td_all > day - WINDOW)
            cal = r_all[mask]
            if len(cal) < MIN_CAL:
                continue
            idx = gd.index
            mu, s, cap = p.loc[idx, model].values, p.loc[idx, "tobit_sigma"].values, p.loc[idx, "cap"].values
            # demand is an integer: D > cap  <=>  D >= cap + 1; continuity threshold cap + 0.5
            p.loc[idx, "prob"] = [(m + sg * cal > c + 0.5).mean() for m, sg, c in zip(mu, s, cap)]
            a = float(np.clip(alpha_t, 0.001, 0.5))
            qlo, qhi = np.quantile(cal, [a / 2, 1 - a / 2])
            p.loc[idx, "lo_aci"], p.loc[idx, "hi_aci"] = mu + s * qlo, mu + s * qhi
            if len(static):
                slo, shi = np.quantile(static, [TARGET_ALPHA / 2, 1 - TARGET_ALPHA / 2])
                p.loc[idx, "lo_static"], p.loc[idx, "hi_static"] = mu + s * slo, mu + s * shi
            y = p.loc[idx, "y_demand"].values
            miss = np.mean((y < mu + s * qlo) | (y > mu + s * qhi))
            alpha_t = alpha_t + GAMMA * (TARGET_ALPHA - miss) * len(idx)
    return p


def window_table(p: pd.DataFrame, combine: str) -> pd.DataFrame:
    """One row per (hospital, ward, origin day, window k)."""
    rows = []
    for (hid, ward, day), g in p.dropna(subset=["prob"]).groupby(["hospital_id", "ward", "day"]):
        g = g.sort_values("h")
        if len(g) < 7:
            continue
        cap, occ = g.cap.iloc[0], g.occ_t.iloc[0]
        free = cap - occ
        current = free <= WARN_RATIO[ward] * cap
        for k in WINDOWS:
            gk = g[g.h <= k]
            pk = gk.prob.values
            prob = 1 - np.prod(1 - pk) if combine == "product" else pk.max()
            rows.append({"hospital_id": hid, "ward": ward, "day": day, "k": k, "prob": prob,
                         "event": int((gk.y_demand > gk.cap).any()), "fixed_rule_alert": int(current),
                         "split": "test" if day >= VAL_END else "val"})
    return pd.DataFrame(rows)


def prf(alert, event):
    alert, event = np.asarray(alert, bool), np.asarray(event, bool)
    tp, fp, fn = (alert & event).sum(), (alert & ~event).sum(), (~alert & event).sum()
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"precision": prec, "recall": rec, "F1": f1, "alerts": int(alert.sum()),
            "events": int(event.sum()), "false_alarms": int(fp), "missed": int(fn),
            "false_alarm_rate": fp / max(1, (~event).sum())}


def evaluate(wt: pd.DataFrame, taus: dict) -> dict:
    out = {}
    for k in WINDOWS:
        g = wt[wt.k == k]
        out[f"within_{k}d"] = {
            "brier_conformal": float(np.mean((g.prob - g.event) ** 2)),
            "brier_climatology": float(np.mean((g.event.mean() - g.event) ** 2)),
            "tau": taus[k],
            "conformal_alert": prf(g.prob >= taus[k], g.event),
            "conformal_alert_tau_0.5": prf(g.prob >= 0.5, g.event),
            "fixed_threshold_rule": prf(g.fixed_rule_alert, g.event),
            "reliability": reliability(g),
        }
    return out


def reliability(g, bins=(0, .1, .3, .5, .7, .9, 1.01)):
    b = pd.cut(g.prob, bins, right=False)
    t = g.groupby(b, observed=True).agg(mean_prob=("prob", "mean"), observed_rate=("event", "mean"),
                                        n=("event", "size"))
    return [{"bin": str(i), **r} for i, r in t.iterrows()]


def coverage(p):
    t = p[(p.split == "test")].dropna(subset=["lo_aci", "lo_static"])
    out = {}
    for name in ("aci", "static"):
        inside = (t.y_demand >= t[f"lo_{name}"]) & (t.y_demand <= t[f"hi_{name}"])
        out[name] = {"coverage": float(inside.mean()), "mean_width": float((t[f"hi_{name}"] - t[f"lo_{name}"]).mean()),
                     "coverage_capped_days": float(inside[t.censored == 1].mean())}
    out["target"] = 1 - TARGET_ALPHA
    return out


def run_model(pred, model):
    p = conformal_probs(pred, model)
    best = None
    for combine in ("product", "max"):
        wt = window_table(p, combine)
        v = wt[wt.split == "val"]
        brier = np.mean((v.prob - v.event) ** 2)
        if best is None or brier < best[0]:
            best = (brier, combine, wt)
    _, combine, wt = best
    taus = {}
    for k in WINDOWS:
        v = wt[(wt.split == "val") & (wt.k == k)]
        grid = np.round(np.arange(0.05, 0.96, 0.05), 2)
        taus[k] = float(max(grid, key=lambda t: prf(v.prob >= t, v.event)["F1"]))
    return p, wt, {"combine": combine, "val": evaluate(wt[wt.split == "val"], taus),
                   "test": evaluate(wt[wt.split == "test"], taus), "interval_coverage_test": coverage(p)}


def main():
    pred = pd.read_csv(RESULTS / "gap1_predictions_val_test.csv")
    report = {"description": "Calibrated shortage alerts (synthetic data, simulation finding).",
              "settings": {"window_days": WINDOW, "aci_gamma": GAMMA, "target_coverage": 1 - TARGET_ALPHA,
                           "fixed_rule": WARN_RATIO}}
    for model in ("lgbm_tobit", "lgbm_occ"):
        p, wt, rep = run_model(pred, model)
        report[model] = rep
        wt.to_csv(RESULTS / f"gap2_alerts_{model}.csv", index=False)
        if model == "lgbm_tobit":
            # residuals of the most recent WINDOW days -> used by /api/prediction for live probabilities
            last = p.target_day.max()
            recent = p[p.target_day > last - WINDOW].dropna(subset=["r"])
            cal = {f"{w}|{int(h)}": g.r.round(4).tolist() for (w, h), g in recent.groupby(["ward", "h"])}
            (ARTIFACTS / "conformal_residuals.json").write_text(json.dumps(
                {"window_days": WINDOW, "taus": {str(k): rep["test"][f"within_{k}d"]["tau"] for k in WINDOWS},
                 "combine": rep["combine"], "residuals": cal}))
    save_json("gap2_metrics.json", report)
    rows = []
    for model in ("lgbm_tobit", "lgbm_occ"):
        for k in WINDOWS:
            t = report[model]["test"][f"within_{k}d"]
            for method in ("conformal_alert", "fixed_threshold_rule"):
                rows.append({"forecast_model": model, "window_days": k, "method": method,
                             "tau": t["tau"] if method == "conformal_alert" else None,
                             "brier": t["brier_conformal"] if method == "conformal_alert" else None, **t[method]})
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS / "gap2_test_summary.csv", index=False)
    print(df[["forecast_model", "window_days", "method", "tau", "precision", "recall", "F1", "false_alarms", "brier"]].round(3).to_string())
    print("coverage", report["lgbm_tobit"]["interval_coverage_test"])


if __name__ == "__main__":
    main()
