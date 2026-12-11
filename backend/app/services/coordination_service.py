"""Multi-hospital coordination: RECOMMENDATION ONLY.

When a patient's hospital lacks a bed or resource, other hospitals are ranked
by a transparent weighted score:

    score = 100 * (0.40 * capacity + 0.30 * proximity + 0.20 * load + 0.10 * transport)

    capacity  = min(1, spare / (3 x quantity needed))  - spare after the target's own waiting demand
    proximity = max(0, 1 - distance_km / 50)           - haversine distance
    load      = 1 - utilisation of that bed/resource type at the target
    transport = 1 if the source has a free ambulance, 0.5 if only the target does, else 0

LOOK-AHEAD (bed needs, research gap 3): the score is then reduced by up to 30 points by the
target ward's boomerang risk = P(the ward is over capacity on day +1 or +2), taken from the live
censoring-aware forecast (/api/prediction/live) with the incoming patient(s) added to its demand.
A patient sent to a ward that fills up tomorrow would have to be moved again ("boomerang").

Nothing is ever transferred automatically.
"""
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.constants import MAX_RECOMMENDATION_DISTANCE_KM, RESOURCE_CATALOG
from app.exceptions import ServiceError, not_found
from app.models import Hospital, Patient, TransferRecommendation
from app.services.capacity import compute_capacity, pending_resource_demand, resource_index
from app.utils import haversine_km, pct, utcnow

LOOKAHEAD_DAYS = 2           # day +1 and +2 after the transfer
LOOKAHEAD_MAX_PENALTY = 30.0  # points subtracted at 100% boomerang risk
HIGH_RISK = 0.5

NOTICE = ("Recommendation only - no patient or resource is transferred automatically. "
          "Final transfer decisions must be taken and coordinated by authorised staff.")


class _Context:
    """Loads every number needed for ranking ONCE per request."""

    def __init__(self, db: Session):
        self.capacity = compute_capacity(db)
        self.demand = pending_resource_demand(db)
        self.resources = resource_index(db)
        self.hospitals = {h.id: h for h in db.scalars(select(Hospital)).all()}
        self._db = db
        self._forecast = None
        self.forecast_error = None

    def forecast(self) -> dict:
        """{(hospital_id, ward): ward forecast} from the live real-data model, loaded once."""
        if self._forecast is None:
            self._forecast = {}
            try:
                from app.services.prediction_service import forecast_live
                for h in forecast_live(self._db)["hospitals"]:
                    for ward, w in h["wards"].items():
                        self._forecast[(h["hospital_id"], ward)] = w
            except Exception as exc:  # model files missing etc.: rank without look-ahead
                self.forecast_error = str(exc)
        return self._forecast


_FORECAST_CACHE: dict = {"at": 0.0, "data": None}
FORECAST_CACHE_SECONDS = 600


def cached_forecast(db: Session) -> dict:
    """The live ward forecast, re-computed at most every 10 minutes (it changes once a day,
    but loading the model on every 15-second refresh of the Beds page would be slow).
    Returns {} if the model is unavailable, so callers simply rank without look-ahead."""
    import time
    now = time.monotonic()
    if _FORECAST_CACHE["data"] is None or now - _FORECAST_CACHE["at"] > FORECAST_CACHE_SECONDS:
        ctx = _Context(db)
        data = ctx.forecast()
        if ctx.forecast_error is None:
            _FORECAST_CACHE.update(at=now, data=data)
        else:
            return {}
    return _FORECAST_CACHE["data"]


def start_forecast_refresher() -> None:
    """Background thread: refresh the cached forecast every few minutes (daemon, never raises)."""
    import threading
    import time

    from app.database import SessionLocal

    def loop():
        time.sleep(5)  # let the server finish starting
        while True:
            try:
                _FORECAST_CACHE["at"] = 0.0  # force a refresh
                with SessionLocal() as db:
                    cached_forecast(db)
            except Exception:
                pass
            time.sleep(FORECAST_CACHE_SECONDS - 60)

    threading.Thread(target=loop, name="forecast-refresher", daemon=True).start()


def _boomerang_risk(ctx: "_Context", hospital_id: int, ward: str, incoming: int) -> Optional[dict]:
    """P(target ward over capacity on day +1 or +2 once `incoming` patients arrive)."""
    w = ctx.forecast().get((hospital_id, ward))
    if not w:
        return None
    from app.services.prediction_service import _real_bundle
    import numpy as np
    _, residuals, _, _ = _real_bundle()
    cap, probs, days = w["capacity"], [], []
    for h, d in enumerate(w["forecast"][:LOOKAHEAD_DAYS], start=1):
        res = np.asarray(residuals.get(f"{ward}|{h}", [0.0]))
        draws = d["demand"] + incoming + d.get("sigma", 1.0) * res   # same draws as the forecast's own P(shortage)
        p = float((draws > cap + 0.5).mean())
        probs.append(p)
        days.append({"date": d["date"], "forecast_demand": round(d["demand"] + incoming, 1), "p_over_capacity": round(p, 3)})
    risk = 1 - float(np.prod([1 - p for p in probs]))
    return {"risk": round(risk, 3), "capacity": cap, "days": days}


def _transport(ctx: _Context, source_id: int, target_id: int) -> tuple[float, str]:
    src = ctx.capacity[source_id]["ambulances_available"]
    tgt = ctx.capacity[target_id]["ambulances_available"]
    if src > 0:
        return 1.0, f"Source hospital has {src} ambulance(s) available for the transfer."
    if tgt > 0:
        return 0.5, f"No free ambulance at source, but the target hospital can dispatch {tgt}."
    return 0.0, "No free ambulance at either hospital - transport must be arranged separately."


def _score(spare: int, quantity: int, distance: float, utilization: float, transport: float) -> tuple[float, dict]:
    capacity = min(1.0, spare / (3 * quantity))
    proximity = max(0.0, 1 - distance / MAX_RECOMMENDATION_DISTANCE_KM)
    load = max(0.0, 1 - utilization / 100)
    total = 100 * (0.40 * capacity + 0.30 * proximity + 0.20 * load + 0.10 * transport)
    breakdown = {
        "capacity": round(capacity * 40, 1), "proximity": round(proximity * 30, 1),
        "load": round(load * 20, 1), "transport": round(transport * 10, 1),
    }
    return round(total, 1), breakdown


def _candidates(ctx: _Context, source_id: int, need_type: str, resource_name: Optional[str],
                quantity: int) -> list[dict]:
    source = ctx.hospitals[source_id]
    results = []
    for hid, c in ctx.capacity.items():
        if hid == source_id:
            continue
        target = ctx.hospitals[hid]
        if need_type in ("ICU Bed", "General Bed"):
            prefix = "icu" if need_type == "ICU Bed" else "general"
            available = c[f"{prefix}_available"]
            reserved = c[f"waiting_{prefix}_demand"]
            utilization = c[f"{prefix}_utilization"]
            unit_label = f"{'ICU' if prefix == 'icu' else 'general'} bed(s)"
        else:
            res = ctx.resources.get((hid, resource_name))
            if res is None:
                continue
            available = res.available_quantity
            reserved = ctx.demand.get((hid, resource_name), 0)
            utilization = pct(res.used_quantity, res.total_quantity)
            unit_label = f"{res.unit} of {resource_name}"
        spare = available - reserved
        if spare < quantity:
            continue
        distance = round(haversine_km(source.latitude, source.longitude, target.latitude, target.longitude), 1)
        transport, transport_reason = _transport(ctx, source_id, hid)
        score, breakdown = _score(spare, quantity, distance, utilization, transport)
        look = _boomerang_risk(ctx, hid, prefix, quantity) if need_type in ("ICU Bed", "General Bed") else None
        if look is not None:
            penalty = round(LOOKAHEAD_MAX_PENALTY * look["risk"], 1)
            score = round(max(0.0, score - penalty), 1)
            breakdown["look_ahead"] = -penalty
        reasons = [
            f"{available} {unit_label} available; {reserved} reserved for its own waiting patients, "
            f"leaving {spare} spare (need {quantity}).",
            f"Approximately {distance} km from {source.name}.",
            f"Current utilisation at this hospital: {utilization}%.",
            transport_reason,
            f"{c['doctors_available']} doctor(s) and {c['nurses_available']} nurse(s) currently available there.",
        ]
        if need_type == "Resource" and available - quantity <= ctx.resources[(hid, resource_name)].threshold:
            reasons.append("Caution: supplying this quantity would take the hospital to or below its "
                           "own minimum threshold.")
        if look is not None:
            d1 = look["days"][0]
            text = (f"Look-ahead: {round(look['risk'] * 100)}% chance this ward is over capacity on day +1 or +2 "
                    f"after the transfer (forecast demand tomorrow {d1['forecast_demand']} vs {look['capacity']} beds).")
            reasons.insert(0, ("BOOMERANG RISK - " + text + " The patient may have to be moved again.")
                           if look["risk"] >= HIGH_RISK else text)
        elif need_type in ("ICU Bed", "General Bed") and ctx.forecast_error:
            reasons.append("Look-ahead unavailable (forecast model not loaded); ranked on today's data only.")
        if not target.emergency_capable:
            reasons.append("Note: this hospital is not marked emergency-capable.")
        results.append({
            "hospital_id": hid, "hospital_name": target.name, "distance_km": distance,
            "available": available, "reserved_for_own_patients": reserved, "spare_capacity": spare,
            "utilization_pct": utilization, "score": score, "score_breakdown": breakdown, "reasons": reasons,
            "boomerang_risk": look["risk"] if look else None,
            "lookahead_days": look["days"] if look else [],
        })
    results.sort(key=lambda r: (-r["score"], r["distance_km"]))
    return results


def _local_available(ctx: _Context, hospital_id: int, need_type: str, resource_name: Optional[str]) -> int:
    if need_type == "ICU Bed":
        return ctx.capacity[hospital_id]["icu_available"]
    if need_type == "General Bed":
        return ctx.capacity[hospital_id]["general_available"]
    res = ctx.resources.get((hospital_id, resource_name))
    return res.available_quantity if res else 0


def _patient_needs(ctx: _Context, patient: Patient) -> list[dict]:
    needs = []
    if patient.status == "Discharged":
        return needs
    if patient.required_bed_type != "None" and patient.bed is None:
        need_type = "ICU Bed" if patient.required_bed_type == "ICU" else "General Bed"
        local = _local_available(ctx, patient.hospital_id, need_type, None)
        shortage = local < 1
        needs.append({
            "need_type": need_type, "need_detail": patient.required_bed_type, "quantity": 1,
            "local_available": local, "local_shortage": shortage, "requirement_id": None,
            "message": (f"No {need_type} free at {patient.hospital_name}; alternatives ranked below."
                        if shortage else f"{local} {need_type}(s) free locally - allocate from the Beds page."),
            "candidates": _candidates(ctx, patient.hospital_id, need_type, None, 1) if shortage else [],
        })
    for req in patient.requirements:
        remaining = req.quantity_required - req.quantity_allocated
        if remaining <= 0:
            continue
        local = _local_available(ctx, patient.hospital_id, "Resource", req.resource_name)
        shortage = local < remaining
        unit = RESOURCE_CATALOG[req.resource_name]["unit"]
        needs.append({
            "need_type": "Resource", "need_detail": req.resource_name, "quantity": remaining,
            "local_available": local, "local_shortage": shortage, "requirement_id": req.id,
            "message": (f"Needs {remaining} {unit} of {req.resource_name}; only {local} available locally."
                        if shortage else f"{local} {unit} available locally - allocate from the Allocation page."),
            "candidates": _candidates(ctx, patient.hospital_id, "Resource", req.resource_name, remaining)
            if shortage else [],
        })
    return needs


def patient_coordination(db: Session, patient_id: int) -> dict:
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise not_found("Patient", patient_id)
    ctx = _Context(db)
    return {
        "patient_id": patient.id, "patient_code": patient.patient_code, "patient_name": patient.full_name,
        "priority_level": patient.priority_level, "hospital_id": patient.hospital_id,
        "hospital_name": patient.hospital_name, "needs": _patient_needs(ctx, patient), "notice": NOTICE,
    }


def patients_needing_support(db: Session) -> list[dict]:
    ctx = _Context(db)
    result = []
    patients = db.scalars(select(Patient).where(Patient.status != "Discharged")
                          .order_by(Patient.priority_score.desc())).all()
    for p in patients:
        needs = _patient_needs(ctx, p)
        if not needs:
            continue
        result.append({
            "patient_id": p.id, "patient_code": p.patient_code, "patient_name": p.full_name,
            "priority_level": p.priority_level, "priority_score": p.priority_score,
            "hospital_id": p.hospital_id, "hospital_name": p.hospital_name,
            "unmet_needs": [f"{n['need_detail']} x{n['quantity']}" if n["need_type"] == "Resource"
                            else n["need_type"] for n in needs],
            "local_shortage": any(n["local_shortage"] for n in needs),
        })
    result.sort(key=lambda r: (not r["local_shortage"], -r["priority_score"]))
    return result


def search_capacity(db: Session, hospital_id: int, need_type: str, resource_name: Optional[str],
                    quantity: int) -> dict:
    hospital = db.get(Hospital, hospital_id)
    if hospital is None:
        raise not_found("Hospital", hospital_id)
    if need_type == "Resource" and not resource_name:
        raise ServiceError(400, "resource_name is required when need_type is 'Resource'.")
    ctx = _Context(db)
    local = _local_available(ctx, hospital_id, need_type, resource_name)
    return {
        "source_hospital_id": hospital.id, "source_hospital_name": hospital.name,
        "need_type": need_type, "need_detail": resource_name if need_type == "Resource" else need_type,
        "quantity": quantity, "local_available": local, "local_shortage": local < quantity,
        "candidates": _candidates(ctx, hospital_id, need_type, resource_name, quantity), "notice": NOTICE,
    }


def save_recommendation(db: Session, patient_id: int, to_hospital_id: int, need_type: str,
                        resource_name: Optional[str], quantity: int) -> TransferRecommendation:
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise ServiceError(400, f"Invalid patient: id {patient_id} does not exist.")
    if patient.status == "Discharged":
        raise ServiceError(409, "Patient is discharged.")
    if to_hospital_id == patient.hospital_id:
        raise ServiceError(400, "Target hospital must differ from the patient's current hospital.")
    if need_type == "Resource" and not resource_name:
        raise ServiceError(400, "resource_name is required when need_type is 'Resource'.")
    ctx = _Context(db)
    if to_hospital_id not in ctx.hospitals:
        raise ServiceError(400, f"Invalid to_hospital_id: {to_hospital_id}.")
    # Re-rank on the server so saved scores/reasons always reflect live data.
    candidates = _candidates(ctx, patient.hospital_id, need_type, resource_name, quantity)
    match = next((c for c in candidates if c["hospital_id"] == to_hospital_id), None)
    if match is None:
        raise ServiceError(409, "The selected hospital no longer has enough spare capacity for this need.")
    rec = TransferRecommendation(
        patient_id=patient.id, from_hospital_id=patient.hospital_id, to_hospital_id=to_hospital_id,
        need_type=need_type, need_detail=resource_name if need_type == "Resource" else need_type,
        quantity=quantity, score=match["score"], distance_km=match["distance_km"],
        reasons=match["reasons"], status="Proposed",
    )
    db.add(rec)
    db.commit()
    return rec


def decide_recommendation(db: Session, rec_id: int, status: str, note: Optional[str]) -> TransferRecommendation:
    rec = db.get(TransferRecommendation, rec_id)
    if rec is None:
        raise not_found("Recommendation", rec_id)
    if rec.status != "Proposed":
        raise ServiceError(409, f"Recommendation already {rec.status.lower()}.")
    rec.status = status
    rec.decision_note = note or (
        "Accepted by administrator - transfer to be coordinated manually." if status == "Accepted"
        else "Rejected by administrator.")
    rec.decided_at = utcnow()
    db.commit()
    return rec


# ---------------------------------------------------------------------------
# Carrying out a transfer (staff-confirmed)
# ---------------------------------------------------------------------------
BED_NEED = {"ICU": "ICU Bed", "General": "General Bed"}


def transfer_patient(db: Session, patient_id: int, to_hospital_id: int,
                     recommendation_id: Optional[int] = None, notes: Optional[str] = None) -> dict:
    """Move a patient to another hospital AFTER a staff member confirms it.

    In one transaction: the patient's bed at the current hospital is freed, reusable
    equipment (ventilators, monitors, ...) goes back to that hospital's stock, the patient
    is registered at the target hospital, the first free bed of the right type there is
    allocated (if none is free they wait in the target's queue), a free ambulance is
    dispatched (marked On-Trip), and the recommendation is recorded as Accepted (a new one is saved if the transfer did not start from one).
    """
    from app.models import Bed, BedAllocationLog, Resource, ResourceAllocation
    from app.services.bed_service import release_bed_record
    from app.services.common import commit_with_alert_sync
    from app.services.priority import apply_priority

    patient = db.scalar(select(Patient).where(Patient.id == patient_id).with_for_update())
    if patient is None:
        raise ServiceError(400, f"Invalid patient: id {patient_id} does not exist.")
    if patient.status == "Discharged":
        raise ServiceError(409, "A discharged patient cannot be transferred.")
    if db.get(Hospital, to_hospital_id) is None:
        raise ServiceError(400, f"Invalid to_hospital_id: {to_hospital_id}.")
    if to_hospital_id == patient.hospital_id:
        raise ServiceError(409, "The patient is already registered at this hospital.")

    rec = None
    if recommendation_id is not None:
        rec = db.get(TransferRecommendation, recommendation_id)
        if rec is None:
            raise not_found("Recommendation", recommendation_id)
        if rec.patient_id != patient.id or rec.to_hospital_id != to_hospital_id:
            raise ServiceError(400, "The recommendation is for a different patient or hospital.")
        if rec.status == "Rejected":
            raise ServiceError(409, "This recommendation was rejected.")
        if rec.from_hospital_id != patient.hospital_id:
            raise ServiceError(409, "The patient has already moved since this recommendation was made.")

    bed_type = patient.required_bed_type if patient.required_bed_type in BED_NEED else None
    if rec is None:
        need = BED_NEED.get(bed_type or "", "General Bed")
        ctx = _Context(db)
        ctx._forecast = {}  # rank on today's capacity, like the live suggestions
        match = next((c for c in _candidates(ctx, patient.hospital_id, need, None, 1)
                      if c["hospital_id"] == to_hospital_id), None)
        if match is None and bed_type:
            raise ServiceError(409, f"No spare {bed_type} bed at the selected hospital.")
        src = ctx.hospitals[patient.hospital_id]
        dst = ctx.hospitals[to_hospital_id]
        rec = TransferRecommendation(
            patient_id=patient.id, from_hospital_id=patient.hospital_id, to_hospital_id=to_hospital_id,
            need_type=need, need_detail=need, quantity=1,
            score=match["score"] if match else 0.0,
            distance_km=match["distance_km"] if match else round(haversine_km(
                src.latitude, src.longitude, dst.latitude, dst.longitude), 1),
            reasons=match["reasons"] if match else [], status="Proposed",
        )
        db.add(rec)

    from_id = patient.hospital_id
    from_name = db.get(Hospital, from_id).name
    to_name = db.get(Hospital, to_hospital_id).name
    reason = notes or f"Transferred to {to_name}"

    # 1. Free the bed at the current hospital.
    old_bed = db.scalar(select(Bed).where(Bed.patient_id == patient.id).with_for_update())
    if old_bed:
        release_bed_record(db, old_bed, reason)

    # 2. Return reusable equipment to the current hospital's stock.
    for req in patient.requirements:
        if req.quantity_allocated == 0:
            continue
        resource = db.scalar(select(Resource).where(
            Resource.hospital_id == from_id, Resource.name == req.resource_name).with_for_update())
        if resource and resource.is_reusable:
            resource.available_quantity = min(resource.total_quantity,
                                              resource.available_quantity + req.quantity_allocated)
            db.add(ResourceAllocation(
                requirement_id=req.id, patient_id=patient.id, resource_id=resource.id,
                hospital_id=from_id, quantity=req.quantity_allocated, action="RELEASE",
                notes="Returned to stock on transfer"))
            req.quantity_allocated = 0
            req.status = "Pending"

    # 3. Register the patient at the target hospital.
    patient.hospital_id = to_hospital_id
    patient.status = "Waiting"
    db.flush()

    # 4. Allocate the first free bed of the right type there.
    new_bed = None
    if bed_type:
        new_bed = db.scalar(
            select(Bed).where(Bed.hospital_id == to_hospital_id, Bed.bed_type == bed_type,
                              Bed.status == "Available")
            .order_by(Bed.bed_number).limit(1).with_for_update(skip_locked=True))
        if new_bed:
            now = utcnow()
            new_bed.status = "Occupied"
            new_bed.patient_id = patient.id
            new_bed.assigned_at = now
            patient.status = "Admitted"
            patient.admitted_at = patient.admitted_at or now
            db.add(BedAllocationLog(bed_id=new_bed.id, patient_id=patient.id, hospital_id=to_hospital_id,
                                    action="ALLOCATE", notes=f"Transfer from {from_name}"))
    apply_priority(patient)

    # 5. Dispatch an ambulance: a free one at the sending hospital first (ALS for ICU patients
    #    when there is one), else one from the receiving hospital. Staff set it back to
    #    Available on the Ambulances page when the trip is over.
    from app.models import Ambulance
    free = db.scalars(select(Ambulance).where(Ambulance.status == "Available",
                                              Ambulance.hospital_id.in_([from_id, to_hospital_id]))
                      .with_for_update(skip_locked=True)).all()
    order = lambda a: (a.hospital_id != from_id,
                       a.ambulance_type != ("ALS" if bed_type == "ICU" else a.ambulance_type),
                       a.vehicle_number)
    ambulance = min(free, key=order) if free else None
    if ambulance:
        ambulance.status = "On-Trip"
        ambulance.current_location = f"Transfer {patient.patient_code}: {from_name} to {to_name}"[:150]

    # 6. Record the decision.
    rec.status = "Accepted"
    rec.decided_at = utcnow()
    rec.decision_note = (f"Transferred: patient moved from {from_name}"
                         + (f" and bed {new_bed.bed_number} allocated" if new_bed
                            else "; waiting for a bed at the new hospital" if bed_type else "")
                         + (f"; ambulance {ambulance.vehicle_number} dispatched." if ambulance
                            else "; no free ambulance, arrange transport manually."))
    commit_with_alert_sync(db)
    db.refresh(rec)
    return {
        "patient_id": patient.id, "patient_name": patient.full_name,
        "from_hospital_id": from_id, "from_hospital_name": from_name,
        "to_hospital_id": to_hospital_id, "to_hospital_name": to_name,
        "bed_number": new_bed.bed_number if new_bed else None,
        "patient_status": patient.status, "recommendation_id": rec.id, "message": rec.decision_note,
        "ambulance": ambulance.vehicle_number if ambulance else None,
    }
