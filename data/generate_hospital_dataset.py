"""
Synthetic daily hospital operations dataset (FICTIONAL DATA).

Generates one record per hospital per day for the 5 fictional hospitals used in
the application, i.e. 5 hospitals x 600 days = 3,000 records, as training data
for the End-Semester forecasting module.

How the data is generated (documented so the dataset can be explained and reproduced):
  * Daily admissions ~ Poisson(rate), where
        rate = base rate of the hospital
               x weekday factor   (higher on Monday, lower at weekends)
               x month factor     (monsoon peak Jul-Sep for dengue/malaria, winter respiratory peak)
               x holiday factor   (fewer planned admissions on national holidays)
               x surge factor     (two outbreak periods)
               x slow growth trend (+3% per year)
  * Each admitted patient stays for a log-normal length of stay.
  * Bed demand = patients who need a bed today (can exceed capacity);
    occupied beds = min(demand, capacity); shortfall = demand - capacity.
  * If the waiting queue grows beyond 3 (general) or 2 (ICU) patients, the excess
    is transferred out to other hospitals (recorded as patients_transferred_out).
  * Resource use (oxygen, ventilators, blood) is derived from occupancy with random variation.
Design choices follow the reviewed literature: Poisson daily arrivals (Xue et al., 2022),
log-normal durations (Yao et al., 2024; Fattahi et al., 2023), weekday effects (Tello et al., 2022).

Run:  python generate_hospital_dataset.py      (same seed -> same dataset every time)
"""
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
START = date(2025, 2, 3)
DAYS = 600                         # 2025-02-03 .. 2026-09-25
OUT = Path(__file__).with_name("hospital_daily_operations_synthetic.csv")

# Same hospitals and capacities as the application's seed data (backend/app/seed_data.py)
HOSPITALS = [
    # id, name, type, general beds, ICU beds, doctors, nurses, ambulances, ventilators,
    # base general admissions/day, base ICU admissions/day, base ED arrivals/day, trauma factor
    (1, "CityCare General Hospital", "Government", 15, 6, 5, 7, 3, 6, 1.90, 0.82, 26, 1.0),
    (2, "Sunrise Multispeciality Hospital", "Private", 20, 10, 5, 8, 3, 12, 2.20, 0.75, 30, 1.0),
    (3, "Green Valley Community Hospital", "Trust", 10, 4, 4, 6, 2, 4, 1.95, 0.35, 22, 1.0),
    (4, "Lakeside District Hospital", "Government", 14, 4, 3, 4, 2, 4, 1.70, 0.40, 20, 1.2),
    (5, "Hillview Trauma & Emergency Centre", "Private", 16, 8, 5, 9, 2, 10, 1.60, 0.60, 28, 1.8),
]
CITY = "Metro City (fictional)"

WEEKDAY = [1.15, 1.08, 1.04, 1.02, 1.00, 0.86, 0.85]              # Mon..Sun
MONTH = {1: 1.10, 2: 1.02, 3: 0.95, 4: 0.93, 5: 0.94, 6: 1.00,
         7: 1.18, 8: 1.28, 9: 1.22, 10: 1.08, 11: 1.03, 12: 1.08}
SEASON = {12: "Winter", 1: "Winter", 2: "Winter", 3: "Summer", 4: "Summer", 5: "Summer",
          6: "Monsoon", 7: "Monsoon", 8: "Monsoon", 9: "Monsoon", 10: "Post-monsoon", 11: "Post-monsoon"}
# Fixed-date national holidays only (exact dates, no year-dependent festivals)
HOLIDAYS = {(1, 1): "New Year's Day", (1, 26): "Republic Day", (8, 15): "Independence Day",
            (10, 2): "Gandhi Jayanti", (12, 25): "Christmas"}
# Two outbreak periods: (start, end, factor, label)
SURGES = [(date(2025, 8, 11), date(2025, 9, 7), 1.45, "Dengue outbreak"),
          (date(2026, 1, 12), date(2026, 1, 31), 1.35, "Respiratory infection surge")]

MAX_QUEUE_GENERAL = 3   # patients waiting beyond capacity before the excess is transferred out
MAX_QUEUE_ICU = 2
LOS_GENERAL = (np.log(4.2), 0.45)   # log-normal (mu, sigma) -> median ~4.2 days
LOS_ICU = (np.log(5.5), 0.50)       # median ~5.5 days


def surge_for(d):
    for s, e, f, label in SURGES:
        if s <= d <= e:
            return f, label
    return 1.0, ""


def cancel_releases(release, t, k):
    """Remove k patients (transferred out) from the future discharge schedule."""
    for day in range(len(release) - 1, t, -1):
        while k and release[day]:
            release[day] -= 1
            k -= 1
        if not k:
            break


def main():
    rng = np.random.default_rng(SEED)
    rows = []
    record_id = 1
    for (hid, name, htype, gen_cap, icu_cap, n_doc, n_nurse, n_amb, n_vent,
         base_gen, base_icu, base_ed, trauma) in HOSPITALS:
        gen_release = np.zeros(DAYS + 400, dtype=int)   # discharges scheduled per future day
        icu_release = np.zeros(DAYS + 400, dtype=int)
        gen_in_house = icu_in_house = 0
        # warm-up: start each hospital near its typical occupancy
        for _ in range(int(base_gen * 4.2)):
            gen_in_house += 1
            gen_release[int(rng.integers(0, 8))] += 1
        for _ in range(int(base_icu * 5.5)):
            icu_in_house += 1
            icu_release[int(rng.integers(0, 10))] += 1

        for t in range(DAYS):
            d = START + timedelta(days=t)
            holiday = HOLIDAYS.get((d.month, d.day), "")
            surge, surge_label = surge_for(d)
            trend = 1 + 0.03 * t / 365
            factor = WEEKDAY[d.weekday()] * MONTH[d.month] * (0.80 if holiday else 1.0) * surge * trend

            ed = int(rng.poisson(base_ed * factor * (1.10 if holiday else 1.0) / (0.80 if holiday else 1.0)))
            adm_gen = int(rng.poisson(base_gen * factor))
            adm_icu = int(rng.poisson(base_icu * factor * (1.1 if surge > 1 else 1.0)))

            dis_gen, dis_icu = int(gen_release[t]), int(icu_release[t])
            gen_in_house += adm_gen - dis_gen
            icu_in_house += adm_icu - dis_icu
            for _ in range(adm_gen):
                gen_release[t + max(1, int(round(rng.lognormal(*LOS_GENERAL))))] += 1
            for _ in range(adm_icu):
                icu_release[t + max(1, int(round(rng.lognormal(*LOS_ICU))))] += 1

            # overflow beyond the tolerated waiting queue is transferred to other hospitals
            out_gen = max(0, gen_in_house - (gen_cap + MAX_QUEUE_GENERAL))
            out_icu = max(0, icu_in_house - (icu_cap + MAX_QUEUE_ICU))
            if out_gen:
                gen_in_house -= out_gen
                cancel_releases(gen_release, t, out_gen)
            if out_icu:
                icu_in_house -= out_icu
                cancel_releases(icu_release, t, out_icu)

            gen_demand, icu_demand = gen_in_house, icu_in_house
            gen_occ, icu_occ = min(gen_demand, gen_cap), min(icu_demand, icu_cap)
            gen_short, icu_short = max(0, gen_demand - gen_cap), max(0, icu_demand - icu_cap)

            critical = icu_demand + int(rng.binomial(gen_demand, 0.08))
            active = gen_demand + icu_demand
            avg_priority = round(float(np.clip(30 + 30 * icu_demand / max(active, 1) + rng.normal(0, 4), 10, 90)), 1)

            doctors = max(1, int(rng.binomial(n_doc, 0.72)))
            nurses = max(1, int(rng.binomial(n_nurse, 0.70)))
            amb_maint = int(rng.random() < 0.08)
            amb_trips = int(rng.poisson(ed * 0.12 * trauma))
            amb_available = max(0, n_amb - amb_maint - min(n_amb, int(rng.binomial(n_amb, min(0.9, 0.18 + amb_trips * 0.03)))))

            resp = {"Winter": 1.20, "Monsoon": 1.10}.get(SEASON[d.month], 1.0)
            oxygen = int(rng.poisson((0.35 * gen_occ + 1.2 * icu_occ) * resp))
            ventilators = min(n_vent, int(rng.binomial(icu_occ, 0.55)))
            blood = int(rng.poisson(0.35 * (adm_gen + adm_icu) * trauma + 0.2 * icu_occ))

            rows.append({
                "record_id": record_id, "date": d.isoformat(), "day_of_week": d.strftime("%A"),
                "month": d.month, "year": d.year, "is_weekend": int(d.weekday() >= 5),
                "is_holiday": int(bool(holiday)), "holiday_name": holiday, "season": SEASON[d.month],
                "surge_period": surge_label,
                "hospital_id": hid, "hospital_name": name, "hospital_type": htype, "city": CITY,
                "general_beds_total": gen_cap, "icu_beds_total": icu_cap,
                "emergency_arrivals": ed, "admissions_general": adm_gen, "admissions_icu": adm_icu,
                "admissions_total": adm_gen + adm_icu, "discharges": dis_gen + dis_icu,
                "patients_transferred_out": out_gen + out_icu,
                "general_bed_demand": gen_demand, "general_beds_occupied": gen_occ,
                "general_bed_shortfall": gen_short,
                "icu_bed_demand": icu_demand, "icu_beds_occupied": icu_occ, "icu_bed_shortfall": icu_short,
                "general_occupancy_rate": round(gen_occ / gen_cap, 3), "icu_occupancy_rate": round(icu_occ / icu_cap, 3),
                "critical_patients": critical, "avg_priority_score": avg_priority,
                "doctors_total": n_doc, "doctors_on_duty": doctors, "nurses_total": n_nurse, "nurses_on_duty": nurses,
                "ambulances_total": n_amb, "ambulances_available": amb_available, "ambulance_trips": amb_trips,
                "oxygen_cylinders_used": oxygen, "ventilators_in_use": ventilators, "ventilators_total": n_vent,
                "blood_units_used": blood,
                "general_bed_shortage_flag": int(gen_short > 0), "icu_shortage_flag": int(icu_short > 0),
            })
            record_id += 1

    df = pd.DataFrame(rows).sort_values(["date", "hospital_id"]).reset_index(drop=True)
    df["record_id"] = range(1, len(df) + 1)
    df.to_csv(OUT, index=False)
    print(f"Wrote {len(df)} records to {OUT.name}")
    return df


if __name__ == "__main__":
    main()
