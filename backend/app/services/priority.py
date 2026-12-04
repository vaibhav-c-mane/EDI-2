"""Transparent, rule-based patient priority scoring (0-100).

The method is a weighted additive score inspired by the structure of published
triage / early-warning systems (e.g. acuity levels in ESI/MTS and vital-sign
bands in NEWS2). It is NOT a copy of any single validated clinical tool and is
intended only for fictional demo data. Every point awarded is returned as a
human-readable reason so the result is explainable.

Components (maximum points):
    Severity (40) + Emergency (15) + Age risk (10) + Waiting time (15)
    + Oxygen saturation (15) + Heart rate (5) = 100

Levels:  >= 70 Critical | 50-69 High | 30-49 Medium | < 30 Low
Red-flag overrides (applied after scoring):
    * SpO2 < 85%                -> level raised to Critical
    * Severity == "Critical"    -> level raised to at least High
"""
from dataclasses import dataclass, field
from typing import Optional

SEVERITY_POINTS = {"Critical": 40, "Severe": 30, "Moderate": 18, "Mild": 8}
EMERGENCY_POINTS = 15
MAX_WAIT_POINTS = 15
MINUTES_PER_WAIT_POINT = 20
LEVEL_ORDER = ["Low", "Medium", "High", "Critical"]


@dataclass
class PriorityResult:
    score: int
    level: str
    reasons: list[dict] = field(default_factory=list)


def _level_from_score(score: int) -> str:
    if score >= 70:
        return "Critical"
    if score >= 50:
        return "High"
    if score >= 30:
        return "Medium"
    return "Low"


def _raise_to(current: str, minimum: str) -> str:
    return minimum if LEVEL_ORDER.index(minimum) > LEVEL_ORDER.index(current) else current


def calculate_priority(
    age: int,
    severity: str,
    is_emergency: bool,
    waiting_time_minutes: int,
    spo2: Optional[int] = None,
    heart_rate: Optional[int] = None,
) -> PriorityResult:
    reasons: list[dict] = []

    def add(factor: str, points: int, detail: str) -> None:
        reasons.append({"factor": factor, "points": points, "detail": detail})

    # 1. Clinical severity
    sev_points = SEVERITY_POINTS[severity]
    add("Severity", sev_points, f"Clinical severity recorded as '{severity}'.")

    # 2. Emergency presentation
    if is_emergency:
        add("Emergency", EMERGENCY_POINTS, "Arrived as an emergency case.")

    # 3. Age-related risk
    if age >= 75:
        add("Age", 10, f"Age {age}: very elderly patients (75+) have higher deterioration risk.")
    elif age >= 65:
        add("Age", 7, f"Age {age}: elderly patient (65-74).")
    elif age < 5:
        add("Age", 8, f"Age {age}: young child (under 5).")
    elif age <= 12:
        add("Age", 4, f"Age {age}: paediatric patient (5-12).")

    # 4. Waiting time (1 point per 20 minutes, capped)
    wait_points = min(MAX_WAIT_POINTS, waiting_time_minutes // MINUTES_PER_WAIT_POINT)
    if wait_points > 0:
        add("Waiting time", wait_points,
            f"Waiting {waiting_time_minutes} min (+1 per {MINUTES_PER_WAIT_POINT} min, max {MAX_WAIT_POINTS}).")

    # 5. Oxygen saturation
    if spo2 is not None:
        if spo2 < 90:
            add("Oxygen saturation", 15, f"SpO2 {spo2}% is below 90% (hypoxaemia).")
        elif spo2 <= 93:
            add("Oxygen saturation", 8, f"SpO2 {spo2}% is borderline low (90-93%).")

    # 6. Heart rate
    if heart_rate is not None:
        if heart_rate > 130 or heart_rate < 40:
            add("Heart rate", 5, f"Heart rate {heart_rate} bpm is in a critical range (>130 or <40).")
        elif heart_rate > 110 or heart_rate <= 50:
            add("Heart rate", 3, f"Heart rate {heart_rate} bpm is abnormal (111-130 or 40-50).")

    score = min(100, sum(r["points"] for r in reasons))
    level = _level_from_score(score)

    # Red-flag overrides (a single dangerous sign should not be averaged away)
    if spo2 is not None and spo2 < 85 and level != "Critical":
        level = "Critical"
        add("Red-flag override", 0, "SpO2 below 85% raises priority to Critical regardless of total score.")
    if severity == "Critical" and LEVEL_ORDER.index(level) < LEVEL_ORDER.index("High"):
        level = _raise_to(level, "High")
        add("Red-flag override", 0, "Critical severity guarantees at least High priority.")

    return PriorityResult(score=score, level=level, reasons=reasons)


def apply_priority(patient) -> None:
    """Recompute and store the priority fields on a Patient ORM object."""
    result = calculate_priority(
        age=patient.age,
        severity=patient.severity,
        is_emergency=patient.is_emergency,
        waiting_time_minutes=patient.waiting_time_minutes,
        spo2=patient.spo2,
        heart_rate=patient.heart_rate,
    )
    patient.priority_score = result.score
    patient.priority_level = result.level
    patient.priority_reasons = result.reasons
