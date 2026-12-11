"""Beds, shortage alerts and the live suggestions list."""


def _patient(client, admin, hospital_id, bed_type="ICU", **extra):
    body = {"full_name": "Test Patient", "gender": "Female", "age": 60, "severity": "Severe",
            "condition": "Pneumonia", "hospital_id": hospital_id, "required_bed_type": bed_type,
            "spo2": 90, **extra}
    r = client.post("/api/patients", headers=admin, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_occupied_bed_cannot_be_given_twice(client, admin):
    beds = client.get("/api/beds", headers=admin, params={"status": "Available"}).json()
    bed = beds[0]
    p1 = _patient(client, admin, bed["hospital_id"], bed["bed_type"])
    p2 = _patient(client, admin, bed["hospital_id"], bed["bed_type"])
    ok = client.post(f"/api/beds/{bed['id']}/allocate", headers=admin, json={"patient_id": p1["id"]})
    assert ok.status_code == 200, ok.text
    again = client.post(f"/api/beds/{bed['id']}/allocate", headers=admin, json={"patient_id": p2["id"]})
    assert again.status_code == 409


def test_shortage_scan_runs(client, admin):
    r = client.post("/api/alerts/scan", headers=admin)
    assert r.status_code == 200, r.text


def test_live_suggestions_are_in_priority_order(client, admin):
    items = client.get("/api/beds/suggestions", headers=admin, params={"limit": 200}).json()["items"]
    scores = [i["priority_score"] for i in items]
    assert scores == sorted(scores, reverse=True)


def test_suggestions_report_boomerang_risk_for_transfers(client, admin):
    items = client.get("/api/beds/suggestions", headers=admin, params={"limit": 200}).json()["items"]
    for i in items:
        if i["action"] == "transfer":
            assert "boomerang_risk" in i
