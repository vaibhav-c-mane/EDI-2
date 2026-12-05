"""Features for the REAL-data model (Italian regional daily hospital occupancy).

A fixed capacity per series is imposed as the q-quantile of its occupancy; inputs are the
capped occupancy (utilisation), real new-case counts and the calendar. Shared by
research/real_data_censored_forecast.py (training) and the prediction service (serving).
"""
import numpy as np
import pandas as pd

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


def build(raw: pd.DataFrame, q: float, require_target: bool = True, caps_by_series: dict | None = None) -> pd.DataFrame:
    """caps_by_series optionally maps region_id -> {"general": beds, "icu": beds}: the real bed
    capacity (used for the app's own hospitals). Without it the q-quantile scenario is imposed."""
    rows = []
    for rid, g in raw.groupby("region_id"):
        g = g.sort_values("date").reset_index(drop=True)
        cases7 = g.new_cases.rolling(7).mean()
        if caps_by_series is not None:
            caps = {w: max(2.0, float(caps_by_series[rid][w])) for w in WARDS}
        else:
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
    out = pd.concat(rows, ignore_index=True).dropna(subset=["u_ma14", "case_g14", "u_lag6"])
    if require_target:
        out = out.dropna(subset=["y_true"])
    out["case_lvl"] = out.case_lvl.fillna(0)
    out["y_obs"] = np.minimum(out.y_true, out.cap) / out.cap
    out["censored"] = (out.y_obs >= 1).astype(int)
    return out
