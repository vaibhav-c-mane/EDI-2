"""Patient priority score (services/priority.py)."""
from app.services.priority import calculate_priority


def test_score_stays_between_0_and_100():
    worst = calculate_priority(age=90, severity="Critical", is_emergency=True,
                               waiting_time_minutes=10000, spo2=60, heart_rate=180)
    best = calculate_priority(age=30, severity="Mild", is_emergency=False, waiting_time_minutes=0,
                              spo2=99, heart_rate=75)
    assert 0 <= best.score <= worst.score <= 100


def test_low_spo2_always_critical():
    r = calculate_priority(age=30, severity="Mild", is_emergency=False, waiting_time_minutes=0, spo2=80)
    assert r.level == "Critical"


def test_critical_severity_is_at_least_high():
    r = calculate_priority(age=25, severity="Critical", is_emergency=False, waiting_time_minutes=0,
                           spo2=99, heart_rate=75)
    assert r.level in ("High", "Critical")


def test_waiting_longer_never_lowers_the_score():
    scores = [calculate_priority(age=50, severity="Moderate", is_emergency=False,
                                 waiting_time_minutes=m).score for m in (0, 60, 200, 600)]
    assert scores == sorted(scores)


def test_every_point_has_a_reason():
    r = calculate_priority(age=70, severity="Severe", is_emergency=True, waiting_time_minutes=60,
                           spo2=88, heart_rate=130)
    assert sum(x["points"] for x in r.reasons) >= r.score
