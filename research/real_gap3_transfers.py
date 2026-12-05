"""Gap 3 on REAL data: look-ahead transfer MIP vs greedy, 21 Italian regions.

Real daily occupancy is the demand; capacity per region/ward is the planning scenario of the
real-data study (75th percentile). Distances are between the regional coordinates published
in the same Protezione Civile file. Forecasts are the out-of-sample forward-chaining
predictions from research/real_data_censored_forecast.py (test blocks 2021H2, 2022H1, 2022H2).
Length of stay of a transferred patient: 7 days (ICU and ward), an assumption.
Run after real_data_censored_forecast.py:  python research/real_gap3_transfers.py
"""
import math

import numpy as np
import pandas as pd

import gap3_lookahead_transfers as g3
from _common import RESULTS, ROOT, save_json

RAW_URL_FILE = ROOT / "data" / "real_italy_regional_hospital_daily.csv"



def haversine(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def main():
    pred = pd.read_csv(RESULTS / "real_gap1_predictions.csv", parse_dates=["date", "target_date"])
    raw = pd.read_csv(RAW_URL_FILE, parse_dates=["date"])
    xy = pd.read_csv(ROOT / "data" / "real_italy_region_coordinates.csv").set_index("region")
    regions = sorted(raw.region.unique())
    rid = {r: i + 1 for i, r in enumerate(regions)}
    g3.DIST = np.array([[haversine(xy.loc[a].values, xy.loc[b].values) for b in regions] for a in regions])
    g3.LOS = {"general": 7, "icu": 7}
    dates = sorted(raw.date.unique())
    day_of = {pd.Timestamp(d): i for i, d in enumerate(dates)}
    pred["day"] = pred.date.map(day_of)
    pred = pred.assign(hospital_id=pred.region_id)
    pred["lgbm_tobit_p80"] = pred.lgbm_tobit + 0.84 * pred.sigma
    fc = {m: {(r.ward, r.hospital_id, r.day, int(r.h)): float(getattr(r, m))
              for r in pred[pred.h <= 2].itertuples()} for m in ("lgbm_occ", "lgbm_tobit", "lgbm_tobit_p80")}
    rows = []
    for ward, col in (("general", "general_ward_occupied"), ("icu", "icu_occupied")):
        dem = raw.pivot(index="date", columns="region_id", values=col).sort_index()
        dem.index = range(len(dem))
        dem = dem[[rid[r] for r in regions]]
        cap = pred[pred.ward == ward].groupby("region_id").cap.first().reindex(dem.columns).values
        for fold, g in pred[pred.ward == ward].groupby("fold"):
            a, b = int(g.day.min()), int(g.day.max())
            for pol in g3.POLICIES:
                rows.append({"fold": fold, "ward": ward, "policy": pol,
                             **g3.simulate(ward, dem, cap, pol, fc, start=a, end=b)})
    df = pd.DataFrame(rows)
    tot = df.groupby("policy")[["transfers", "boomerangs", "waiting_patient_days", "km"]].sum()
    tot["boomerang_rate"] = tot.boomerangs / tot.transfers.clip(lower=1)
    tot = tot.loc[g3.POLICIES]
    df.to_csv(RESULTS / "real_gap3_results.csv", index=False)
    save_json("real_gap3_metrics.json", {
        "description": "Look-ahead transfer MIP on real Italian regional occupancy (capacity scenario q=0.75).",
        "los_days": g3.LOS, "by_fold_ward": df.to_dict(orient="records"), "total": tot.reset_index().to_dict(orient="records")})
    print(tot.round(3).to_string())


if __name__ == "__main__":
    main()
