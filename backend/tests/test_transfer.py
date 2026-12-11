"""Carrying out a confirmed transfer (POST /api/coordination/transfer)."""
import pytest


@pytest.fixture()
def full_icu_patient(client, admin, fresh_db):
    """A waiting ICU patient at a hospital whose ICU is full, and a hospital with a free ICU bed."""
    beds = client.get("/api/beds", headers=admin, params={"bed_type": "ICU"}).json()
    free = {}
    for b in beds:
        if b["status"] == "Available":
            free.setdefault(b["hospital_id"], []).append(b)
    source = next(h for h in {b["hospital_id"] for b in beds} if h in free)
    target = next(h for h in free if h != source)
    # fill the source ICU with new patients so it has no free bed
    for b in free[source]:
        p = client.post("/api/patients", headers=admin, json={
            "full_name": "Filler", "gender": "Male", "age": 50, "severity": "Mild", "condition": "Observation",
            "hospital_id": source, "required_bed_type": "ICU"}).json()
        assert client.post(f"/api/beds/{b['id']}/allocate", headers=admin, json={"patient_id": p["id"]}).status_code == 200
    patient = client.post("/api/patients", headers=admin, json={
        "full_name": "Needs ICU", "gender": "Female", "age": 72, "severity": "Critical", "condition": "Septic shock",
        "hospital_id": source, "required_bed_type": "ICU", "spo2": 84}).json()
    return patient, source, target


def test_transfer_moves_patient_and_allocates_bed(client, admin, full_icu_patient):
    patient, source, target = full_icu_patient
    r = client.post("/api/coordination/transfer", headers=admin,
                    json={"patient_id": patient["id"], "to_hospital_id": target})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["bed_number"] and out["patient_status"] == "Admitted"
    if out["ambulance"]:
        amb = [a for a in client.get("/api/ambulances", headers=admin).json() if a["vehicle_number"] == out["ambulance"]]
        assert amb and amb[0]["status"] == "On-Trip"

    p = client.get(f"/api/patients/{patient['id']}", headers=admin).json()
    assert p["hospital_id"] == target and p["status"] == "Admitted"
    beds = client.get("/api/beds", headers=admin, params={"hospital_id": target}).json()
    assert any(b["patient_id"] == patient["id"] for b in beds)

    recs = client.get("/api/coordination/recommendations", headers=admin,
                      params={"patient_id": patient["id"]}).json()
    assert recs[0]["status"] == "Accepted" and recs[0]["transferred"] is True


def test_target_sees_incoming_patient(client, admin, full_icu_patient):
    patient, source, _ = full_icu_patient
    everyone = client.get("/api/beds/suggestions", headers=admin, params={"limit": 200}).json()["items"]
    mine = next(i for i in everyone if i["patient_id"] == patient["id"])
    assert mine["action"] == "transfer"
    at_target = client.get("/api/beds/suggestions", headers=admin,
                           params={"hospital_id": mine["to_hospital_id"], "limit": 200}).json()["items"]
    row = next(i for i in at_target if i["patient_id"] == patient["id"])
    assert row["incoming"] is True


def test_transfer_from_saved_recommendation(client, admin, full_icu_patient):
    patient, source, target = full_icu_patient
    rec = client.post("/api/coordination/recommendations", headers=admin, json={
        "patient_id": patient["id"], "to_hospital_id": target, "need_type": "ICU Bed", "quantity": 1})
    assert rec.status_code == 201, rec.text
    r = client.post("/api/coordination/transfer", headers=admin, json={
        "patient_id": patient["id"], "to_hospital_id": target, "recommendation_id": rec.json()["id"]})
    assert r.status_code == 200, r.text
    assert r.json()["recommendation_id"] == rec.json()["id"]
    # the same recommendation cannot be carried out twice
    again = client.post("/api/coordination/transfer", headers=admin, json={
        "patient_id": patient["id"], "to_hospital_id": target, "recommendation_id": rec.json()["id"]})
    assert again.status_code == 409


def test_cannot_transfer_to_same_hospital(client, admin, full_icu_patient):
    patient, source, _ = full_icu_patient
    r = client.post("/api/coordination/transfer", headers=admin,
                    json={"patient_id": patient["id"], "to_hospital_id": source})
    assert r.status_code == 409
