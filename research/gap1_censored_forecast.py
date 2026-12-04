"""Gap 1 - Censored-demand forecasting.

Question: when a ward is full, recorded occupancy = capacity and hides true demand.
Does a censoring-aware model forecast TRUE demand better than models trained on
occupancy, especially on capped days?

Models (all use only observed occupancy-side inputs; see app/ml/features.py):
  persistence   y_hat = occupancy today
  ridge_occ     linear regression trained on occupancy (naive)
  lgbm_occ      LightGBM trained on occupancy (naive)
  tobit         linear Tobit, right-censored at capacity (censoring-aware)
  lgbm_tobit    LightGBM with Tobit likelihood objective (censoring-aware)

Split by target day: 1-420 train, 421-510 validation, 511-600 test.
Metric: MASE against true demand (scale = mean |d_t - d_{t-1}| on training days
for that hospital/ward), plus MAE and bias; reported overall and on capped days.
Run: python research/gap1_censored_forecast.py
"""
import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

from _common import ARTIFACTS, DATA, RESULTS, SEED, save_json
from app.ml.censored import TobitRegressor, lgbm_tobit_objective
from app.ml.features import FEATURES, TRAIN_END, build_supervised, load

SIGMA_COLS = ["log_cap", "is_icu"]
LGB_PARAMS = dict(learning_rate=0.03, num_leaves=15, min_data_in_leaf=40, feature_fraction=0.8,
                  bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0, verbose=-1, seed=SEED)
ROUNDS = 400


def mase_scales(df_raw: pd.DataFrame) -> dict:
    scales = {}
    tr = df_raw[df_raw["day"] <= TRAIN_END]
    for ward, col in (("general", "general_bed_demand"), ("icu", "icu_bed_demand")):
        for hid, s in tr.groupby("hospital_id"):
            scales[(hid, ward)] = float(np.mean(np.abs(np.diff(s[col].values)))) or 1.0
    return scales


def fit_models(sup: pd.DataFrame) -> dict:
    tr = sup[sup.split == "train"]
    X, y = tr[FEATURES].values, tr["y_occ"].values
    models = {}
    models["ridge_occ"] = make_pipeline(StandardScaler(), Ridge(alpha=1.0)).fit(X, y)
    models["lgbm_occ"] = lgb.train(LGB_PARAMS | {"objective": "regression"},
                                   lgb.Dataset(X, y, init_score=tr["occ_t"].values), ROUNDS)
    tob = TobitRegressor().fit(X, y, tr["cap"].values, tr["censored"].values, tr[SIGMA_COLS].values)
    models["tobit"] = tob
    sigma = tob.predict_sigma(tr[SIGMA_COLS].values)
    obj = lgbm_tobit_objective(tr["cap"].values, tr["censored"].values, sigma)
    models["lgbm_tobit"] = lgb.train(LGB_PARAMS | {"objective": obj},
                                     lgb.Dataset(X, y, init_score=tr["occ_t"].values), ROUNDS)
    return models


def predict_all(models: dict, d: pd.DataFrame) -> pd.DataFrame:
    X = d[FEATURES].values
    out = d[["hospital_id", "ward", "day", "date", "h", "target_day", "target_date", "cap",
             "occ_t", "y_occ", "y_demand", "censored", "split"]].copy()
    out["persistence"] = d["occ_t"].values
    out["ridge_occ"] = models["ridge_occ"].predict(X)
    out["lgbm_occ"] = models["lgbm_occ"].predict(X) + d["occ_t"].values
    out["tobit"] = models["tobit"].predict(X)
    out["lgbm_tobit"] = models["lgbm_tobit"].predict(X) + d["occ_t"].values
    out["tobit_sigma"] = models["tobit"].predict_sigma(d[SIGMA_COLS].values)
    return out


MODELS = ["persistence", "ridge_occ", "lgbm_occ", "tobit", "lgbm_tobit"]


def evaluate(pred: pd.DataFrame, scales: dict) -> dict:
    sc = np.array([scales[(h, w)] for h, w in zip(pred.hospital_id, pred.ward)])
    subsets = {"all": np.ones(len(pred), bool), "capped_days": pred.censored.values == 1,
               "uncapped_days": pred.censored.values == 0,
               "shortage_days": (pred.y_demand > pred.cap).values}
    res = {}
    for name, m in subsets.items():
        res[name] = {"n": int(m.sum())}
        for mod in MODELS:
            e = pred[mod].values[m] - pred.y_demand.values[m]
            res[name][mod] = {"MASE": float(np.mean(np.abs(e) / sc[m])), "MAE": float(np.mean(np.abs(e))),
                              "RMSE": float(np.sqrt(np.mean(e ** 2))), "bias": float(np.mean(e))}
    return res


def main():
    raw = load(DATA)
    sup = build_supervised(raw)
    scales = mase_scales(raw)
    models = fit_models(sup)
    pred = predict_all(models, sup[sup.split != "train"])
    pred.to_csv(RESULTS / "gap1_predictions_val_test.csv", index=False)

    report = {"description": "Censored-demand forecasting; errors vs TRUE demand (synthetic data).",
              "split": {"train_days": "1-420", "val_days": "421-510", "test_days": "511-600"},
              "n_rows": sup.split.value_counts().to_dict(),
              "censoring_rate_train": float(sup[sup.split == "train"].censored.mean()),
              "tobit_converged": models["tobit"].converged_}
    for split in ("val", "test"):
        p = pred[pred.split == split]
        report[split] = {"all_horizons": evaluate(p, scales),
                         "by_horizon": {int(h): evaluate(g, scales)["all"] for h, g in p.groupby("h")},
                         "by_ward": {w: evaluate(g, scales) for w, g in p.groupby("ward")}}
    # pick serving model by validation MASE on capped days, ties broken by overall
    v = report["val"]["all_horizons"]
    best = min(MODELS[1:], key=lambda m: (v["all"][m]["MASE"] + v["capped_days"][m]["MASE"]))
    report["selected_model"] = best
    path = save_json("gap1_metrics.json", report)

    rows = []
    for subset, d in report["test"]["all_horizons"].items():
        for mod in MODELS:
            rows.append({"subset": subset, "model": mod, **d[mod]})
    pd.DataFrame(rows).to_csv(RESULTS / "gap1_test_summary.csv", index=False)

    serving = {k: models[k] for k in ("lgbm_occ", "tobit", "lgbm_tobit")}   # what /api/prediction needs
    joblib.dump({"models": serving, "features": FEATURES, "sigma_cols": SIGMA_COLS,
                 "selected": best, "trained_on_days": f"1-{TRAIN_END}"}, ARTIFACTS / "demand_models.joblib")
    t = report["test"]["all_horizons"]
    print(f"saved {path}; selected={best}")
    for subset in ("all", "capped_days", "shortage_days"):
        print(subset, {m: round(t[subset][m]["MASE"], 3) for m in MODELS},
              "bias", {m: round(t[subset][m]["bias"], 2) for m in MODELS})


if __name__ == "__main__":
    main()
