"""Real-data validation of Gaps 1 and 2 (censored-demand forecasting + calibrated alerts).

Data: official daily hospital occupancy of 21 Italian regions, 2020-09-01..2022-12-31
(Italian Civil Protection, CC-BY-4.0; see data/prepare_real_italy_dataset.py).
Series: general ward ("ricoverati con sintomi") and ICU ("terapia intensiva") per region = 42 series.

Design (semi-synthetic censoring on real demand, the standard way to test a censoring
method when the uncensored truth must be known):
  * the REAL occupancy is the true demand D;
  * a fixed capacity c is imposed per series = the q-quantile of its occupancy
    (q = 0.75 main scenario; 0.60 and 0.90 as sensitivity);
  * models only see the capped series min(D, c) plus real new-case counts (a demand
    driver that beds cannot cap) and the calendar; they are scored against real D.
Evaluation: forward-chaining, three 6-month test blocks (2021H2, 2022H1, 2022H2). For each
block the model is trained on everything up to 60 days before the block; those 60 days are
the out-of-sample conformal calibration window (Gap 2); the block is the test set.
Run: python research/real_data_censored_forecast.py   (~2 minutes)
"""
import json

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd

from _common import ARTIFACTS, RESULTS, ROOT, SEED, save_json
from app.ml.censored import TobitRegressor, lgbm_tobit_objective

DATA = ROOT / "data" / "real_italy_regional_hospital_daily.csv"
WARDS = {"general": "general_ward_occupied", "icu": "icu_occupied"}
FOLDS = [("2021H2", "2021-07-01", "2021-12-31"), ("2022H1", "2022-01-01", "2022-06-30"),
         ("2022H2", "2022-07-01", "2022-12-31")]
CAL_DAYS, HORIZONS, WINDOWS = 60, range(1, 8), (1, 3, 7)
SCENARIOS = (0.60, 0.75, 0.90)
MAIN_Q = 0.75
WARN_UTIL = {"general": 0.90, "icu": 0.85}          # current fixed rule (10% / 15% free)
FEATURES = ["u_t", "u_lag1", "u_lag2", "u_lag3", "u_lag6", "u_ma7", "u_ma14", "capped_t",
            "capped_frac7", "capped_streak", "other_u_t", "case_g7", "case_g14", "case_lvl",
            "is_icu", "log_cap", "h", "tgt_dow_sin", "tgt_dow_cos", "tgt_month_sin", "tgt_month_cos"]
SIGMA_COLS = ["log_cap", "is_icu"]
LGB = dict(learning_rate=0.03, num_leaves=15, min_data_in_leaf=60, feature_fraction=0.8,
           bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0, verbose=-1, seed=SEED)
ROUNDS = 400
MODELS = ["persistence", "lgbm_occ", "tobit", "lgbm_tobit"]


def build(raw: pd.DataFrame, q: float) -> pd.DataFrame:
    rows = []
    for rid, g in raw.groupby("region_id"):
        g = g.sort_values("date").reset_index(drop=True)
        cases7 = g.new_cases.rolling(7).mean()
        caps = {w: max(2.0, float(np.ceil(g[c].quantile(q)))) for w, c in WARDS.items()}
        obs = {w: np.minimum(g[c].values, caps[w]) for w, c in WARDS.items()}
        for ward, col in WARDS.items():
            cap, D = caps[ward], g[col].astype(float).values
            u = pd.Series(obs[ward] / cap)
            other = "icu" if ward == "general" else "general"
            capped = (u >= 1).astype(float)
            streak = capped.groupby((capped != capped.shift()).cumsum()).cumsum() * capped
            base = pd.DataFrame({
                "region_id": rid, "region": g.region, "ward": ward, "date": g.date, "day": np.arange(len(g)),
                "cap": cap, "occ_obs_t": obs[ward], "u_t": u, "u_lag1": u.shift(1), "u_lag2": u.shift(2),
                "u_lag3": u.shift(3), "u_lag6": u.shift(6), "u_ma7": u.rolling(7).mean(),
                "u_ma14": u.rolling(14).mean(), "capped_t": capped, "capped_frac7": capped.rolling(7).mean(),
                "capped_streak": streak, "other_u_t": obs[other] / caps[other],
                "case_g7": np.log((cases7 + 1) / (cases7.shift(7) + 1)),
                "case_g14": np.log((cases7 + 1) / (cases7.shift(14) + 1)),
                "case_lvl": np.log1p(cases7) - np.log1p(cases7.rolling(90, min_periods=30).mean()),
                "is_icu": float(ward == "icu"), "log_cap": np.log(cap),
            })
            for h in HORIZONS:
                r = base.copy()
                r["h"] = float(h)
                r["target_date"] = r.date + pd.Timedelta(days=h)
                r["y_true"] = pd.Series(D).shift(-h).values
                dow, mon = r.target_date.dt.dayofweek, r.target_date.dt.month
                r["tgt_dow_sin"], r["tgt_dow_cos"] = np.sin(2 * np.pi * dow / 7), np.cos(2 * np.pi * dow / 7)
                r["tgt_month_sin"], r["tgt_month_cos"] = np.sin(2 * np.pi * mon / 12), np.cos(2 * np.pi * mon / 12)
                rows.append(r)
    out = pd.concat(rows, ignore_index=True).dropna(subset=["y_true", "u_ma14", "case_g14", "u_lag6"])
    out["case_lvl"] = out.case_lvl.fillna(0)
    out["y_obs"] = np.minimum(out.y_true, out.cap) / out.cap
    out["censored"] = (out.y_obs >= 1).astype(int)
    return out


def fit(tr: pd.DataFrame) -> dict:
    X, y, base = tr[FEATURES].values, tr.y_obs.values, tr.u_t.values
    m = {"lgbm_occ": lgb.train(LGB | {"objective": "regression"}, lgb.Dataset(X, y, init_score=base), ROUNDS)}
    tob = TobitRegressor().fit(X, y, np.ones(len(tr)), tr.censored.values, tr[SIGMA_COLS].values)
    m["tobit"] = tob
    obj = lgbm_tobit_objective(np.ones(len(tr)), tr.censored.values, tob.predict_sigma(tr[SIGMA_COLS].values))
    m["lgbm_tobit"] = lgb.train(LGB | {"objective": obj}, lgb.Dataset(X, y, init_score=base), ROUNDS)
    return m


def predict(m: dict, d: pd.DataFrame) -> pd.DataFrame:
    X, cap = d[FEATURES].values, d.cap.values
    p = d[["region_id", "region", "ward", "date", "target_date", "h", "cap", "occ_obs_t", "u_t", "y_true", "censored"]].copy()
    p["persistence"] = d.u_t.values * cap
    p["lgbm_occ"] = (m["lgbm_occ"].predict(X) + d.u_t.values) * cap
    p["tobit"] = m["tobit"].predict(X) * cap
    p["lgbm_tobit"] = (m["lgbm_tobit"].predict(X) + d.u_t.values) * cap
    p["sigma"] = m["tobit"].predict_sigma(d[SIGMA_COLS].values) * cap
    return p


def scores(p: pd.DataFrame, scale: dict) -> dict:
    sc = np.array([scale[(r, w)] for r, w in zip(p.region_id, p.ward)])
    out = {}
    for name, mask in {"all": np.ones(len(p), bool), "capped_days": p.censored.values == 1,
                       "over_capacity_days": (p.y_true > p.cap).values}.items():
        out[name] = {"n": int(mask.sum())}
        for mod in MODELS:
            e = p[mod].values[mask] - p.y_true.values[mask]
            out[name][mod] = {"MASE": float(np.mean(np.abs(e) / sc[mask])) if mask.any() else None,
                              "bias": float(np.mean(e)) if mask.any() else None}
    return out


def prf(alert, event):
    alert, event = np.asarray(alert, bool), np.asarray(event, bool)
    tp, fp, fn = (alert & event).sum(), (alert & ~event).sum(), (~alert & event).sum()
    pr = tp / (tp + fp) if tp + fp else 0.0
    rc = tp / (tp + fn) if tp + fn else 0.0
    return {"precision": pr, "recall": rc, "F1": 2 * pr * rc / (pr + rc) if pr + rc else 0.0,
            "alerts": int(alert.sum()), "events": int(event.sum()), "false_alarms": int(fp)}


def conformal(cal: pd.DataFrame, test: pd.DataFrame, model: str):
    """Rolling conformal P(D > cap) and ACI 90% intervals; residuals only from known outcomes."""
    allp = pd.concat([cal, test], ignore_index=True)
    allp["r"] = (allp.y_true - allp[model]) / allp.sigma
    t = allp[allp.date >= test.date.min()].copy()
    t["prob"], t["covered_aci"], t["covered_static"] = np.nan, np.nan, np.nan
    for (ward, h), g in t.groupby(["ward", "h"]):
        hist = allp[(allp.ward == ward) & (allp.h == h)]
        static = hist[hist.target_date < test.date.min()].r.values
        alpha = 0.10
        for date, gd in g.groupby("date"):
            known = hist[(hist.target_date <= date) & (hist.target_date > date - pd.Timedelta(days=CAL_DAYS))].r.values
            mu, s, cap, y = gd[model].values, gd.sigma.values, gd.cap.values, gd.y_true.values
            t.loc[gd.index, "prob"] = [(m_ + s_ * known > c + 0.5).mean() for m_, s_, c in zip(mu, s, cap)]
            a = float(np.clip(alpha, 0.001, 0.5))
            lo, hi = np.quantile(known, [a / 2, 1 - a / 2])
            inside = (y >= mu + s * lo) & (y <= mu + s * hi)
            t.loc[gd.index, "covered_aci"] = inside.astype(float)
            slo, shi = np.quantile(static, [0.05, 0.95])
            t.loc[gd.index, "covered_static"] = ((y >= mu + s * slo) & (y <= mu + s * shi)).astype(float)
            alpha += 0.005 * (0.10 - (1 - inside.mean())) * len(gd)
    rows = []
    for (rid, ward, date), g in t.groupby(["region_id", "ward", "date"]):
        g = g.sort_values("h")
        if len(g) < 7:
            continue
        rule = g.u_t.iloc[0] >= WARN_UTIL[ward]
        for k in WINDOWS:
            gk = g[g.h <= k]
            rows.append({"region_id": rid, "ward": ward, "date": date, "k": k,
                         "prob": 1 - np.prod(1 - gk.prob.values), "event": int((gk.y_true > gk.cap).any()),
                         "fixed_rule": int(rule)})
    return t, pd.DataFrame(rows)


def main():
    raw = pd.read_csv(DATA, parse_dates=["date"])
    report = {"description": "Real-data validation (Italian regional daily hospital occupancy, CC-BY-4.0). "
                             "Capacity is an imposed scenario; models see only capped occupancy + cases.",
              "series": int(raw.region_id.nunique() * 2), "days": int(raw.date.nunique()),
              "folds": [f[0] for f in FOLDS], "scenarios": {}}
    summary, alert_rows = [], []
    for q in SCENARIOS:
        sup = build(raw, q)
        preds, fold_scores, alert_tabs, cov = [], {}, [], []
        for name, start, end in FOLDS:
            start, end = pd.Timestamp(start), pd.Timestamp(end)
            cal_start = start - pd.Timedelta(days=CAL_DAYS)
            tr = sup[sup.target_date < cal_start]
            m = fit(tr)
            scale = {k: (float(np.mean(np.abs(np.diff(g.sort_values("date").drop_duplicates("date").y_true.values)))) or 1.0)
                     for k, g in tr[tr.h == 1].groupby(["region_id", "ward"])}
            cal = predict(m, sup[(sup.target_date >= cal_start) & (sup.target_date < start)])
            test = predict(m, sup[(sup.date >= start) & (sup.date <= end - pd.Timedelta(days=7))])
            test["fold"] = name
            preds.append(test)
            fold_scores[name] = scores(test, scale)
            if q == MAIN_Q:
                for model in ("lgbm_tobit", "lgbm_occ"):
                    t, wt = conformal(cal, test, model)
                    wt["fold"], wt["model"] = name, model
                    alert_tabs.append(wt)
                    if model == "lgbm_tobit":
                        cov.append({"fold": name, "aci": float(t.covered_aci.mean()), "static": float(t.covered_static.mean())})
        allp = pd.concat(preds, ignore_index=True)
        # pooled score over folds (each fold uses its own MASE scale -> average fold results)
        pooled = {s: {mod: {"MASE": float(np.mean([fold_scores[f][s][mod]["MASE"] for f in fold_scores
                                                   if fold_scores[f][s][mod]["MASE"] is not None])),
                            "bias": float(np.mean([fold_scores[f][s][mod]["bias"] for f in fold_scores
                                                   if fold_scores[f][s][mod]["bias"] is not None]))}
                      for mod in MODELS} | {"n": int(sum(fold_scores[f][s]["n"] for f in fold_scores))}
                  for s in ("all", "capped_days", "over_capacity_days")}
        report["scenarios"][str(q)] = {"capacity_quantile": q, "censored_share_test": float(allp.censored.mean()),
                                       "by_fold": fold_scores, "mean_over_folds": pooled}
        for s, d in pooled.items():
            for mod in MODELS:
                summary.append({"capacity_quantile": q, "subset": s, "n": d["n"], "model": mod, **d[mod]})
        if q == MAIN_Q:
            allp.to_csv(RESULTS / "real_gap1_predictions.csv", index=False)
            wt = pd.concat(alert_tabs, ignore_index=True)
            g2 = {"coverage_90": cov, "by_window": {}}
            for k in WINDOWS:
                e = {}
                for model in ("lgbm_tobit", "lgbm_occ"):
                    w = wt[(wt.k == k) & (wt.model == model)]
                    e[model] = {"brier": float(np.mean((w.prob - w.event) ** 2)),
                                "tau_0.5": prf(w.prob >= 0.5, w.event), "tau_0.3": prf(w.prob >= 0.3, w.event)}
                    if model == "lgbm_tobit":
                        e["fixed_threshold_rule"] = prf(w.fixed_rule, w.event)
                        e["climatology_brier"] = float(np.mean((w.event.mean() - w.event) ** 2))
                g2["by_window"][f"within_{k}d"] = e
                for meth, r in (("conformal tau=0.5 (censoring-aware)", e["lgbm_tobit"]["tau_0.5"]),
                                ("conformal tau=0.5 (naive)", e["lgbm_occ"]["tau_0.5"]),
                                ("current fixed threshold", e["fixed_threshold_rule"])):
                    alert_rows.append({"window_days": k, "method": meth, **r})
            report["gap2_alerts_q0.75"] = g2
    save_json("real_gap1_gap2_metrics.json", report)
    pd.DataFrame(summary).to_csv(RESULTS / "real_gap1_summary.csv", index=False)
    pd.DataFrame(alert_rows).to_csv(RESULTS / "real_gap2_summary.csv", index=False)

    # final serving model on all data (main scenario)
    sup = build(raw, MAIN_Q)
    last_target = sup.target_date.max()
    m = fit(sup[sup.target_date <= last_target - pd.Timedelta(days=CAL_DAYS)])
    cal = predict(m, sup[sup.target_date > last_target - pd.Timedelta(days=CAL_DAYS)])
    cal["r"] = (cal.y_true - cal.lgbm_tobit) / cal.sigma
    joblib.dump({"models": m, "features": FEATURES, "sigma_cols": SIGMA_COLS, "capacity_quantile": MAIN_Q,
                 "trained_until": str((last_target - pd.Timedelta(days=CAL_DAYS)).date())},
                ARTIFACTS / "real_italy_models.joblib")
    (ARTIFACTS / "real_italy_residuals.json").write_text(json.dumps(
        {f"{w}|{int(h)}": g.r.round(4).tolist() for (w, h), g in cal.groupby(["ward", "h"])}))

    s = pd.DataFrame(summary)
    print(s.pivot_table(index=["capacity_quantile", "subset"], columns="model", values="MASE").round(3).to_string())
    print(pd.DataFrame(alert_rows).round(3).to_string())
    print("coverage", report["gap2_alerts_q0.75"]["coverage_90"])


if __name__ == "__main__":
    main()
