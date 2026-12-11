"""Live bed suggestions.

Worked out fresh on every request from the current data, so the list follows
each patient's condition (priority score, SpO2, heart rate, severity) and
waiting time as they change. Waiting patients who need a bed are taken in
priority order (ties: longest wait first) and each one is matched to:

  1. a free bed of the right type at their own hospital, else
  2. the best other hospital with a spare bed of that type (the Coordination
     page's ranking on capacity, distance, load and transport, including the
     2-day forecast look-ahead for boomerang risk; the forecast is cached for
     10 minutes so the list still loads fast), else
  3. "keep in queue" when no spare bed exists anywhere.

Nothing is allocated or transferred automatically: staff accept a suggestion.
When the list is filtered to one hospital, patients suggested for transfer INTO that
hospital are included too, marked "incoming", so the target sees who is coming.
"""
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Bed, Patient
from app.services.coordination_service import _candidates, _Context, cached_forecast
from app.utils import utcnow

NEED = {"ICU": "ICU Bed", "General": "General Bed"}


def _why(p: Patient) -> list[str]:
    """The biggest factors behind the patient's score, largest first."""
    reasons = sorted((r for r in (p.priority_reasons or []) if r.get("points", 0) > 0),
                     key=lambda r: -r["points"])
    out = []
    for r in reasons[:3]:
        if r["factor"] == "Oxygen saturation" and p.spo2 is not None:
            out.append(f"SpO₂ {p.spo2}%")
        elif r["factor"] == "Heart rate" and p.heart_rate is not None:
            out.append(f"HR {p.heart_rate} bpm")
        elif r["factor"] == "Severity":
            out.append(p.severity)
        elif r["factor"] == "Age":
            out.append(f"age {p.age}")
        elif r["factor"] == "Waiting time":
            out.append(f"waiting {p.waiting_time_minutes} min")
        else:
            out.append(r["factor"].lower())
    return out


def live_suggestions(db: Session, hospital_id: Optional[int] = None, limit: int = 20) -> dict:
    free: dict[tuple[int, str], list[Bed]] = {}
    for bed in db.scalars(select(Bed).where(Bed.status == "Available").order_by(Bed.bed_number)):
        free.setdefault((bed.hospital_id, bed.bed_type), []).append(bed)

    patients = db.scalars(
        select(Patient)
        .outerjoin(Bed, Bed.patient_id == Patient.id)
        .where(Patient.status == "Waiting", Patient.required_bed_type.in_(list(NEED)), Bed.id.is_(None))
        .order_by(Patient.priority_score.desc(), Patient.waiting_time_minutes.desc(), Patient.id)
    ).all()

    ctx = None
    items = []
    for p in patients:
        pool = free.get((p.hospital_id, p.required_bed_type), [])
        item = {
            "patient_id": p.id, "patient_code": p.patient_code, "full_name": p.full_name,
            "hospital_id": p.hospital_id, "hospital_name": p.hospital_name, "condition": p.condition,
            "severity": p.severity, "priority_score": p.priority_score, "priority_level": p.priority_level,
            "waiting_time_minutes": p.waiting_time_minutes, "required_bed_type": p.required_bed_type,
            "why": _why(p),
        }
        if pool:
            bed = pool.pop(0)  # taken: lower-priority patients can't be offered the same bed
            item.update(action="allocate", bed_id=bed.id, bed_number=bed.bed_number, ward=bed.ward)
        else:
            if ctx is None:
                ctx = _Context(db)
                # Look ahead with the live forecast (cached for 10 min, so the 15-s refresh stays fast):
                # a hospital likely to be over capacity tomorrow loses up to 30 points (boomerang risk).
                ctx._forecast = cached_forecast(db)
            options = _candidates(ctx, p.hospital_id, NEED[p.required_bed_type], None, 1)
            if options:
                best = options[0]
                item.update(action="transfer", to_hospital_id=best["hospital_id"],
                            to_hospital_name=best["hospital_name"], distance_km=best["distance_km"],
                            spare=best["spare_capacity"], boomerang_risk=best.get("boomerang_risk"))
            else:
                item.update(action="wait")
        if hospital_id is None or p.hospital_id == hospital_id:
            items.append(item)
        elif item.get("action") == "transfer" and item.get("to_hospital_id") == hospital_id:
            # Shown at the target too, so its staff see who is about to arrive.
            items.append({**item, "incoming": True})

    return {"generated_at": utcnow(), "waiting_for_bed": len(items), "items": items[:limit]}
