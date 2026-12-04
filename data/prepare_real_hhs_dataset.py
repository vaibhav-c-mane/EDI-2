"""
Build a REAL, named-hospital dataset (~3,000 records) from the public U.S. HHS dataset
"COVID-19 Reported Patient Impact and Hospital Capacity by Facility".

Source (U.S. Department of Health & Human Services, HealthData.gov):
  https://healthdata.gov/Hospital/COVID-19-Reported-Patient-Impact-and-Hospital-Capa/anag-cw7u
  Weekly (Friday-Thursday) facility-level hospital utilisation, from 31 July 2020.

Steps:
  1. Open the link above -> Export -> CSV, and save it in this folder as
       hhs_facility_raw.csv
     (it is large; downloading can take a while)
  2. Run:
       python prepare_real_hhs_dataset.py --state MI --city "DETROIT" --hospitals 15
     This keeps the N hospitals in that city with the most complete weekly records.
     15 hospitals x ~190 weeks gives roughly 3,000 records.
  3. Output: hospital_capacity_real_hhs.csv (real hospital names, one row per hospital per week)

Notes:
  * HHS replaces small values (1-3) with -999999 for privacy; these are converted to empty (missing).
  * Column names below match the published file; if HHS renames a column, the script stops and
    prints the columns it found so the mapping can be updated.
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
RAW = HERE / "hhs_facility_raw.csv"
OUT = HERE / "hospital_capacity_real_hhs.csv"

COLUMNS = {                                   # HHS column  ->  our column
    "hospital_pk": "hospital_id",
    "hospital_name": "hospital_name",
    "city": "city",
    "state": "state",
    "zip": "zip",
    "collection_week": "week_start",
    "total_beds_7_day_avg": "total_beds",
    "inpatient_beds_used_7_day_avg": "inpatient_beds_used",
    "total_icu_beds_7_day_avg": "icu_beds_total",
    "icu_beds_used_7_day_avg": "icu_beds_used",
}
SUPPRESSED = -999999


def main():
    ap = argparse.ArgumentParser(description="Prepare a named-hospital dataset from HHS data")
    ap.add_argument("--state", default="MI", help="Two-letter state code, e.g. MI, NY, TX")
    ap.add_argument("--city", default="DETROIT", help="City name as written in the file (upper case)")
    ap.add_argument("--hospitals", type=int, default=15, help="Number of hospitals to keep")
    ap.add_argument("--raw", default=str(RAW), help="Path to the downloaded HHS CSV")
    args = ap.parse_args()

    raw = Path(args.raw)
    if not raw.exists():
        sys.exit(f"File not found: {raw}\nDownload the CSV from the source link and save it with this name.")

    header = pd.read_csv(raw, nrows=0).columns
    missing = [c for c in COLUMNS if c not in header]
    if missing:
        sys.exit(f"These expected columns were not found: {missing}\nColumns in file: {list(header)}")

    chunks = []
    for chunk in pd.read_csv(raw, usecols=list(COLUMNS), chunksize=200_000, low_memory=False):
        sel = chunk[(chunk["state"].str.upper() == args.state.upper())
                    & (chunk["city"].str.upper() == args.city.upper())]
        if len(sel):
            chunks.append(sel)
    if not chunks:
        sys.exit(f"No hospitals found for city={args.city!r}, state={args.state!r}.")
    df = pd.concat(chunks).rename(columns=COLUMNS)

    numeric = ["total_beds", "inpatient_beds_used", "icu_beds_total", "icu_beds_used"]
    for col in numeric:
        df[col] = pd.to_numeric(df[col], errors="coerce").mask(lambda s: s == SUPPRESSED)

    df["week_start"] = pd.to_datetime(df["week_start"]).dt.date
    complete = df.dropna(subset=["inpatient_beds_used", "total_beds"])
    keep = complete.groupby("hospital_id").size().sort_values(ascending=False).head(args.hospitals).index
    df = df[df["hospital_id"].isin(keep)].sort_values(["week_start", "hospital_name"]).reset_index(drop=True)

    df["inpatient_occupancy_rate"] = (df["inpatient_beds_used"] / df["total_beds"]).round(3)
    df["icu_occupancy_rate"] = (df["icu_beds_used"] / df["icu_beds_total"]).round(3)
    df.insert(0, "record_id", range(1, len(df) + 1))
    df["source"] = "U.S. HHS, COVID-19 Reported Patient Impact and Hospital Capacity by Facility (HealthData.gov, anag-cw7u)"
    df.to_csv(OUT, index=False)
    print(f"Wrote {len(df)} records for {df['hospital_name'].nunique()} hospitals to {OUT.name}")
    print(df.groupby("hospital_name").size().to_string())


if __name__ == "__main__":
    main()
