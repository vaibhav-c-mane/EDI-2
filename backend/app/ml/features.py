"""Leakage-safe feature builder for censored bed-demand forecasting.

The hospital only *records* occupied beds, which are capped at capacity:
    occupied_t = min(demand_t, capacity)
True demand (`*_bed_demand`) and the shortfall columns are therefore NEVER used
as model inputs; they are used only as the evaluation target.

One row = (hospital, ward, origin day t, horizon h). Inputs use information
observed up to and including day t; the target is day t+h.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

WARDS = {
    "general": {"occ": "general_beds_occupied", "cap": "general_beds_total",
                "demand": "general_bed_demand", "adm": "admissions_general"},
    "icu": {"occ": "icu_beds_occupied", "cap": "icu_beds_total",
            "demand": "icu_bed_demand", "adm": "admissions_icu"},
}
HORIZONS = list(range(1, 8))
TRAIN_END, VAL_END = 420, 510          # day index: 1-420 train, 421-510 val, 511-600 test

FEATURES = [
    "occ_t", "occ_lag1", "occ_lag2", "occ_lag3", "occ_lag6", "occ_ma7", "occ_ma14",
    "util_t", "capped_t", "capped_frac7", "cap", "log_cap",
    "adm_t", "adm_ma7", "ed_t", "ed_ma7", "dis_t", "xfer_out_ma7", "surge_t",
    "is_icu", "h", "tgt_dow_sin", "tgt_dow_cos", "tgt_weekend", "tgt_holiday",
    "tgt_month_sin", "tgt_month_cos",
] + [f"hosp_{i}" for i in range(1, 6)]


def load(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["date"])
    df = df.sort_values(["hospital_id", "date"]).reset_index(drop=True)
    df["day"] = df.groupby("hospital_id").cumcount() + 1
    return df


def _ward_frame(df: pd.DataFrame, ward: str) -> pd.DataFrame:
    w = WARDS[ward]
    out = pd.DataFrame({
        "hospital_id": df["hospital_id"], "date": df["date"], "day": df["day"],
        "ward": ward, "occ": df[w["occ"]].astype(float), "cap": df[w["cap"]].astype(float),
        "demand": df[w["demand"]].astype(float), "adm": df[w["adm"]].astype(float),
        "ed": df["emergency_arrivals"].astype(float), "dis": df["discharges"].astype(float),
        "xfer_out": df["patients_transferred_out"].astype(float),
        "surge": df["surge_period"].notna().astype(float),
        "dow": df["date"].dt.dayofweek, "month": df["date"].dt.month,
        "weekend": df["is_weekend"].astype(float), "holiday": df["is_holiday"].astype(float),
    })
    return out


def origin_features(s: pd.DataFrame) -> pd.DataFrame:
    """Features known at the end of day t for a single (hospital, ward) series."""
    g = s.copy()
    o = g["occ"]
    g["occ_t"] = o
    for k in (1, 2, 3, 6):
        g[f"occ_lag{k}"] = o.shift(k)
    g["occ_ma7"] = o.rolling(7).mean()
    g["occ_ma14"] = o.rolling(14).mean()
    g["util_t"] = o / g["cap"]
    g["capped_t"] = (o >= g["cap"]).astype(float)
    g["capped_frac7"] = g["capped_t"].rolling(7).mean()
    g["log_cap"] = np.log(g["cap"])
    g["adm_t"] = g["adm"]
    g["adm_ma7"] = g["adm"].rolling(7).mean()
    g["ed_t"] = g["ed"]
    g["ed_ma7"] = g["ed"].rolling(7).mean()
    g["dis_t"] = g["dis"]
    g["xfer_out_ma7"] = g["xfer_out"].rolling(7).mean()
    g["surge_t"] = g["surge"]
    g["is_icu"] = float(g["ward"].iloc[0] == "icu")
    for i in range(1, 6):
        g[f"hosp_{i}"] = float(g["hospital_id"].iloc[0] == i)
    return g


def _target_calendar(g: pd.DataFrame, dates: pd.Series) -> pd.DataFrame:
    dow = dates.dt.dayofweek
    month = dates.dt.month
    g["tgt_dow_sin"] = np.sin(2 * np.pi * dow / 7).values
    g["tgt_dow_cos"] = np.cos(2 * np.pi * dow / 7).values
    g["tgt_weekend"] = (dow >= 5).astype(float).values
    g["tgt_month_sin"] = np.sin(2 * np.pi * month / 12).values
    g["tgt_month_cos"] = np.cos(2 * np.pi * month / 12).values
    return g


def build_supervised(df: pd.DataFrame, horizons=HORIZONS) -> pd.DataFrame:
    """Rows for every (hospital, ward, origin t, horizon h) with known target."""
    rows = []
    for ward in WARDS:
        wf = _ward_frame(df, ward)
        for _, s in wf.groupby("hospital_id"):
            s = s.reset_index(drop=True)
            g = origin_features(s)
            for h in horizons:
                r = g.copy()
                r["h"] = float(h)
                r["target_day"] = r["day"] + h
                r["target_date"] = r["date"] + pd.Timedelta(days=h)
                r["y_occ"] = s["occ"].shift(-h)
                r["y_demand"] = s["demand"].shift(-h)
                r["tgt_holiday"] = s["holiday"].shift(-h)
                r = _target_calendar(r, r["target_date"])
                rows.append(r)
    out = pd.concat(rows, ignore_index=True)
    out = out.dropna(subset=["y_occ", "occ_ma14"]).reset_index(drop=True)
    out["censored"] = (out["y_occ"] >= out["cap"]).astype(int)
    out["split"] = np.where(out["target_day"] <= TRAIN_END, "train",
                            np.where(out["target_day"] <= VAL_END, "val", "test"))
    # avoid train rows whose target leaks into validation (origin must also be in train range)
    return out


def latest_origin_rows(df: pd.DataFrame, horizons=HORIZONS) -> pd.DataFrame:
    """Feature rows for the most recent day of each series (for live forecasts)."""
    rows = []
    holidays = {}
    for ward in WARDS:
        wf = _ward_frame(df, ward)
        for _, s in wf.groupby("hospital_id"):
            g = origin_features(s.reset_index(drop=True)).iloc[[-1]]
            for h in horizons:
                r = g.copy()
                r["h"] = float(h)
                r["target_date"] = r["date"] + pd.Timedelta(days=h)
                r["tgt_holiday"] = float(holidays.get(h, 0.0))
                r = _target_calendar(r, r["target_date"])
                rows.append(r)
    return pd.concat(rows, ignore_index=True)
