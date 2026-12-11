"""Audit trail: every successful change is logged with the user who made it."""
from conftest import login


def test_changes_are_logged_with_the_user(client, admin):
    client.post("/api/alerts/scan", headers=admin)
    log = client.get("/api/auth/activity", headers=admin, params={"limit": 5}).json()
    assert log[0]["username"] == "admin" and log[0]["action"] == "Ran a shortage scan"


def test_reads_and_failures_are_not_logged(client, admin):
    before = client.get("/api/auth/activity", headers=admin, params={"limit": 500}).json()
    client.get("/api/patients", headers=admin)
    client.post("/api/beds/999999/allocate", headers=admin, json={"patient_id": 1})  # 404
    after = client.get("/api/auth/activity", headers=admin, params={"limit": 500}).json()
    assert len(after) == len(before)


def test_only_admin_reads_the_log(client, admin):
    client.post("/api/auth/users", headers=admin,
                json={"username": "staff9", "password": "staff-pass-9", "role": "staff"})
    staff = login(client, "staff9", "staff-pass-9")
    assert client.get("/api/auth/activity", headers=staff).status_code == 403
