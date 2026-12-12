"""Login, tokens, roles and password management."""
from conftest import ADMIN_PASSWORD, login


def test_health_is_open(client):
    assert client.get("/api/health").status_code == 200


def test_api_needs_a_token(client):
    assert client.get("/api/patients").status_code == 401


def test_wrong_password_is_refused(client):
    r = client.post("/api/auth/login", json={"username": "admin", "password": "nope"})
    assert r.status_code == 401


def test_viewer_can_read_but_not_write(client, admin):
    r = client.post("/api/auth/users", headers=admin,
                    json={"username": "viewer1", "password": "viewer-pass-1", "role": "viewer"})
    assert r.status_code == 201, r.text
    viewer = login(client, "viewer1", "viewer-pass-1")
    assert client.get("/api/patients", headers=viewer).status_code == 200
    assert client.post("/api/alerts/scan", headers=viewer).status_code == 403
    # a viewer cannot manage users either
    assert client.get("/api/auth/users", headers=viewer).status_code in (403,)


def test_change_own_password(client, admin):
    client.post("/api/auth/users", headers=admin,
                json={"username": "staff1", "password": "staff-pass-1", "role": "staff"})
    staff = login(client, "staff1", "staff-pass-1")
    bad = client.post("/api/auth/change-password", headers=staff,
                      json={"current_password": "wrong", "new_password": "staff-pass-2"})
    assert bad.status_code == 400
    ok = client.post("/api/auth/change-password", headers=staff,
                     json={"current_password": "staff-pass-1", "new_password": "staff-pass-2"})
    assert ok.status_code == 200
    login(client, "staff1", "staff-pass-2")


def test_admin_resets_a_forgotten_password(client, admin):
    client.post("/api/auth/users", headers=admin,
                json={"username": "staff2", "password": "forgotten-1", "role": "staff"})
    uid = next(u["id"] for u in client.get("/api/auth/users", headers=admin).json() if u["username"] == "staff2")
    r = client.post(f"/api/auth/users/{uid}/reset-password", headers=admin, json={"new_password": "brand-new-1"})
    assert r.status_code == 200
    login(client, "staff2", "brand-new-1")
    assert client.post("/api/auth/login", json={"username": "staff2", "password": "forgotten-1"}).status_code == 401


def test_staff_cannot_reset_passwords(client, admin):
    staff = login(client, "staff1", "staff-pass-2")
    uid = client.get("/api/auth/users", headers=admin).json()[0]["id"]
    r = client.post(f"/api/auth/users/{uid}/reset-password", headers=staff, json={"new_password": "hacked-pass"})
    assert r.status_code == 403


def test_last_admin_and_self_cannot_be_deleted(client, admin):
    me = next(u for u in client.get("/api/auth/users", headers=admin).json() if u["username"] == "admin")
    assert client.delete(f"/api/auth/users/{me['id']}", headers=admin).status_code == 409
    login(client, "admin", ADMIN_PASSWORD)


def test_too_many_wrong_passwords_locks_the_login(client, admin):
    client.post("/api/auth/users", headers=admin,
                json={"username": "locky", "password": "right-pass-1", "role": "staff"})
    codes = [client.post("/api/auth/login", json={"username": "locky", "password": "bad"}).status_code
             for _ in range(5)]
    assert codes == [401] * 5
    locked = client.post("/api/auth/login", json={"username": "locky", "password": "right-pass-1"})
    assert locked.status_code == 429
    uid = next(u["id"] for u in client.get("/api/auth/users", headers=admin).json() if u["username"] == "locky")
    client.post(f"/api/auth/users/{uid}/reset-password", headers=admin, json={"new_password": "right-pass-2"})
    login(client, "locky", "right-pass-2")


def test_lock_is_per_device(client, admin):
    client.post("/api/auth/users", headers=admin,
                json={"username": "locky2", "password": "right-pass-1", "role": "staff"})
    for _ in range(5):
        client.post("/api/auth/login", json={"username": "locky2", "password": "bad"},
                    headers={"X-Forwarded-For": "203.0.113.9"})
    assert client.post("/api/auth/login", json={"username": "locky2", "password": "right-pass-1"},
                       headers={"X-Forwarded-For": "203.0.113.9"}).status_code == 429
    # the real user on another device can still log in
    assert client.post("/api/auth/login", json={"username": "locky2", "password": "right-pass-1"},
                       headers={"X-Forwarded-For": "198.51.100.7"}).status_code == 200


def test_demo_guest_can_look_but_not_change(client):
    r = client.post("/api/auth/demo")
    assert r.status_code == 200 and r.json()["user"]["role"] == "viewer"
    guest = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=guest).json()["username"] == "guest"
    assert client.get("/api/dashboard/summary", headers=guest).status_code == 200
    assert client.get("/api/patients", headers=guest).status_code == 200
    # reading-only calculations are allowed, changes are not
    assert client.post("/api/alerts/scan", headers=guest).status_code == 403
    assert client.post("/api/auth/change-password", headers=guest,
                       json={"current_password": "x", "new_password": "12345678"}).status_code == 403
    assert client.get("/api/auth/users", headers=guest).status_code == 403
    assert client.get("/api/auth/activity", headers=guest).status_code == 403
