"""Daily bed census for the app's own hospitals: the input history of the live forecast.

* record_today()  snapshots today's beds/patients tables (demand = occupied + waiting).
* ensure_history() back-fills missing days before the first live day, so the model has the
  ~3 months of lags it needs on a fresh install. Back-filled rows are marked source='seeded'
  and come from the project's synthetic daily-operations file for the same hospital (matched
  by name; otherwise the hospital with the closest bed count), rescaled to the real capacity and to
  today's real demand level.
Every day the app is used adds one more real ('live') day, so the seeded share shrinks.
"""
from __future__ import annotations

import os
from datetime import date, datetime, time, timedelta
from pathlib import Path

from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session

from app.models import Bed, DailyCensus, Hospital, Patient

HISTORY_DAYS = 120
ROOT = Path(__file__).resolve().parents[3]
SEED_PATH = Path(os.getenv("FORECAST_DATA_PATH", ROOT / "data" / "hospital_daily_operations_synthetic.csv"))


def today() -> date:
    """Server-local calendar day (IST on the project machines)."""
    return date.today()


def _snapshot(db: Session, hospital_id: int) -> dict:
    beds = db.execute(
        select(Bed.bed_type,
               func.sum(case((Bed.status != "Maintenance", 1), else_=0)),
               func.sum(case((Bed.status == "Occupied", 1), else_=0)))
        .where(Bed.hospital_id == hospital_id).group_by(Bed.bed_type)
    ).all()
    cap = {t: (int(c or 0), int(o or 0)) for t, c, o in beds}
    waiting = dict(db.execute(
        select(Patient.required_bed_type, func.count(Patient.id))
        .where(Patient.hospital_id == hospital_id, Patient.status == "Waiting")
        .group_by(Patient.required_bed_type)
    ).all())
    start = datetime.combine(today(), time.min).astimezone()
    arrivals = db.scalar(select(func.count(Patient.id)).where(
        and_(Patient.hospital_id == hospital_id, Patient.created_at >= start))) or 0
    return {
        "general_capacity": cap.get("General", (0, 0))[0], "general_occupied": cap.get("General", (0, 0))[1],
        "icu_capacity": cap.get("ICU", (0, 0))[0], "icu_occupied": cap.get("ICU", (0, 0))[1],
        "general_waiting": int(waiting.get("General", 0)), "icu_waiting": int(waiting.get("ICU", 0)),
        "new_arrivals": int(arrivals),
    }


def record_today(db: Session) -> None:
    """Upsert today's live row for every hospital (refreshed on each call)."""
    d = today()
    for (hid,) in db.execute(select(Hospital.id)).all():
        snap = _snapshot(db, hid)
        row = db.scalar(select(DailyCensus).where(DailyCensus.hospital_id == hid, DailyCensus.census_date == d))
        if row is None:
            db.add(DailyCensus(hospital_id=hid, census_date=d, source="live", **snap))
        else:
            for k, v in snap.items():
                setattr(row, k, v)
            row.source = "live"
    db.commit()


def _seed_profile(name: str, general_cap: int):
    import pandas as pd

    raw = pd.read_csv(SEED_PATH, parse_dates=["date"])
    if name in set(raw.hospital_name):
        g = raw[raw.hospital_name == name]
    else:
        caps = raw.groupby("hospital_name").general_beds_total.first()
        g = raw[raw.hospital_name == (caps - general_cap).abs().idxmin()]
    return g.sort_values("date")


def _level(target: float, current: float) -> float:
    return min(3.0, max(0.3, (target + 0.5) / (current + 0.5)))


def ensure_history(db: Session) -> int:
    """Back-fill seeded rows for days before each hospital's first row. Returns rows added."""
    added = 0
    for h in db.scalars(select(Hospital)).all():
        first = db.scalar(select(func.min(DailyCensus.census_date)).where(DailyCensus.hospital_id == h.id))
        first = first or today()
        need = HISTORY_DAYS - (today() - first).days
        if need <= 0:
            continue
        live = db.scalar(select(DailyCensus).where(DailyCensus.hospital_id == h.id, DailyCensus.census_date == first))
        gcap = live.general_capacity if live else 10
        icap = live.icu_capacity if live else 4
        prof = _seed_profile(h.name, gcap).tail(need)
        sg = gcap / max(1, prof.general_beds_total.iloc[-1])
        si = icap / max(1, prof.icu_beds_total.iloc[-1])
        if live:  # level-match the seeded curve to today's real demand so the seam is not a jump
            sg *= _level(live.general_occupied + live.general_waiting, prof.general_bed_demand.tail(7).mean() * sg)
            si *= _level(live.icu_occupied + live.icu_waiting, prof.icu_bed_demand.tail(7).mean() * si)
        days = [first - timedelta(days=len(prof) - i) for i in range(len(prof))]
        for d, r in zip(days, prof.itertuples()):
            gd, idm = round(r.general_bed_demand * sg), round(r.icu_bed_demand * si)
            db.add(DailyCensus(
                hospital_id=h.id, census_date=d, source="seeded",
                general_capacity=gcap, icu_capacity=icap,
                general_occupied=min(gd, gcap), icu_occupied=min(idm, icap),
                general_waiting=max(0, gd - gcap), icu_waiting=max(0, idm - icap),
                new_arrivals=int(r.emergency_arrivals)))
            added += 1
    db.commit()
    return added
