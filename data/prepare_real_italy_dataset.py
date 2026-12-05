"""
Build the REAL daily hospital dataset used for real-data training (End-Semester).

Source: Italian Civil Protection Department (Dipartimento della Protezione Civile),
official daily COVID-19 data by region, licence CC-BY-4.0:
  https://github.com/pcm-dpc/COVID-19  (file dati-regioni/dpc-covid19-ita-regioni.csv)

Why this source: it is official, public, daily, hospital-level occupancy for 21 regions
(general ward = "ricoverati_con_sintomi", ICU = "terapia_intensiva"). The U.S. HHS
facility data (prepare_real_hhs_dataset.py) is weekly and needs a manual download.

Window kept: 2020-09-01 .. 2022-12-31 (reporting became weekly in 2023).
Output: data/real_italy_regional_hospital_daily.csv  (21 regions x 852 days)

Run:  python data/prepare_real_italy_dataset.py          (downloads ~8.5 MB)
      python data/prepare_real_italy_dataset.py --raw path/to/dpc-covid19-ita-regioni.csv
"""
import argparse
from pathlib import Path

import pandas as pd

URL = "https://raw.githubusercontent.com/pcm-dpc/COVID-19/master/dati-regioni/dpc-covid19-ita-regioni.csv"
OUT = Path(__file__).parent / "real_italy_regional_hospital_daily.csv"
START, END = "2020-09-01", "2022-12-31"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=URL, help="local copy of the regional CSV (default: download)")
    args = ap.parse_args()
    d = pd.read_csv(args.raw, encoding="utf-8-sig", parse_dates=["data"])
    d["date"] = d["data"].dt.normalize()
    d = d[(d.date >= START) & (d.date <= END)]
    out = pd.DataFrame({
        "date": d.date.dt.date,
        "region_code": d.codice_regione.astype(int) * 100 + d.denominazione_regione.factorize()[0],
        "region": d.denominazione_regione,
        "general_ward_occupied": d.ricoverati_con_sintomi.astype(int),
        "icu_occupied": d.terapia_intensiva.astype(int),
        "icu_admissions": d.ingressi_terapia_intensiva,
        "new_cases": d.nuovi_positivi.clip(lower=0),
        "deaths_cum": d.deceduti,
    })
    # Trento and Bolzano share codice_regione 4 in the source; make ids unique and stable
    out["region_id"] = out.region.map({r: i + 1 for i, r in enumerate(sorted(out.region.unique()))})
    out = out.drop(columns="region_code").sort_values(["region_id", "date"])
    out["deaths_new"] = out.groupby("region_id").deaths_cum.diff().clip(lower=0)
    out.to_csv(OUT, index=False)
    xy = d.groupby("denominazione_regione")[["lat", "long"]].first().reset_index()
    xy.rename(columns={"denominazione_regione": "region"}).to_csv(OUT.parent / "real_italy_region_coordinates.csv", index=False)
    print(f"saved {OUT} rows={len(out)} regions={out.region_id.nunique()} days={out.date.nunique()}")


if __name__ == "__main__":
    main()
