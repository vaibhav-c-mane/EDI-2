"""Automated check of the RUNNING backend (uses only the Python standard library).

Start the API first (uvicorn app.main:app --reload --port 8000), then in a
second terminal from the backend folder:

    python scripts/verify_backend.py

It logs in first: set HRA_USERNAME / HRA_PASSWORD, or it asks for the admin password.
Point it at another server with HRA_API (default http://localhost:8000/api).

All checks are read-only or are *rejected* operations, so running this does
not change your data.
"""
import getpass
import json
import os
import sys
import urllib.error
import urllib.request

BASE = os.environ.get("HRA_API", "http://localhost:8000/api").rstrip("/")
passed = failed = 0
TOKEN = ""


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {})})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read() or b"null")
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read() or b"null")


def check(name, condition, info=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"  [PASS] {name}")
    else:
        failed += 1
        print(f"  [FAIL] {name} {info}")


def main():
    try:
        status, health = call("GET", "/health")
    except urllib.error.URLError:
        print(f"Backend is not reachable at {BASE} - start uvicorn first.")
        sys.exit(1)

    global TOKEN
    username = os.environ.get("HRA_USERNAME", "admin")
    password = os.environ.get("HRA_PASSWORD") or getpass.getpass(f"Password for {username}: ")
    status, login = call("POST", "/auth/login", {"username": username, "password": password})
    if status != 200:
        print(f"Login failed ({status}): {login}")
        sys.exit(1)
    TOKEN = login["access_token"]
    print("\n0. Login")
    check("login returns a token", bool(TOKEN))
    TOKEN, saved = "", TOKEN
    st, _ = call("GET", "/patients")
    check("API refuses requests without a token (401)", st == 401, st)
    TOKEN = saved

    print("\n1. Connectivity")
    check("GET /health returns ok", status == 200 and health.get("database") == "connected", health)
    check("5 hospitals seeded", health.get("hospitals") == 5, health)

    print("\n2. Core data")
    _, patients = call("GET", "/patients")
    _, doctors = call("GET", "/doctors")
    _, nurses = call("GET", "/nurses")
    _, ambulances = call("GET", "/ambulances")
    _, beds = call("GET", "/beds")
    _, resources = call("GET", "/resources")
    check(f"30-50 patients ({len(patients)})", 30 <= len(patients) <= 50)
    check(f"20+ doctors ({len(doctors)})", len(doctors) >= 20)
    check(f"30+ nurses ({len(nurses)})", len(nurses) >= 30)
    check(f"10+ ambulances ({len(ambulances)})", len(ambulances) >= 10)
    check("general and ICU beds exist", {b["bed_type"] for b in beds} == {"General", "ICU"})
    check("every patient has a priority score + reasons",
          all(p["priority_reasons"] and 0 <= p["priority_score"] <= 100 for p in patients))

    print("\n3. Dashboard, shortages, alerts")
    _, dash = call("GET", "/dashboard/summary")
    check("dashboard KPIs present", dash["kpis"]["total_hospitals"] == 5)
    _, shortages = call("GET", "/shortages")
    types = {s["shortage_type"] for s in shortages}
    for t in ("ICU_SHORTAGE", "GENERAL_BED_SHORTAGE", "DOCTOR_SHORTAGE", "NURSE_SHORTAGE",
              "AMBULANCE_SHORTAGE", "RESOURCE_SHORTAGE"):
        check(f"shortage detected: {t}", t in types)
    _, alerts = call("GET", "/alerts?open_only=true")
    check(f"open alerts auto-created ({len(alerts)})", len(alerts) >= len(shortages))

    print("\n4. Consistency rules (these operations MUST be rejected)")
    occupied = next(b for b in beds if b["status"] == "Occupied")
    free = next(b for b in beds if b["status"] == "Available")
    code, body = call("POST", f"/beds/{occupied['id']}/allocate", {"patient_id": patients[0]["id"]})
    check("cannot allocate an occupied bed (409)", code == 409, body)
    code, body = call("POST", f"/beds/{free['id']}/allocate", {"patient_id": 999999})
    check("cannot allocate to an invalid patient (400)", code == 400, body)
    code, body = call("POST", "/patients", {
        "full_name": "Invalid FK", "age": 30, "gender": "Male", "condition": "Test", "severity": "Mild",
        "hospital_id": 999999})
    check("invalid hospital foreign key rejected (400)", code == 400, body)
    code, body = call("POST", "/resources", {"hospital_id": 1, "name": "Ventilator",
                                             "total_quantity": 5, "available_quantity": -1, "threshold": 1})
    check("negative quantity rejected (422)", code == 422, body)

    _, reqs = call("GET", "/requirements?status=Pending")
    blocked = next((r for r in reqs if r["local_available"] < r["remaining_quantity"]), None)
    if blocked:
        code, body = call("POST", f"/requirements/{blocked['id']}/allocate", {})
        check("allocation beyond availability rejected (409)", code == 409, body)

    print("\n5. Multi-hospital coordination")
    _, needing = call("GET", "/coordination/patients-needing-support")
    short = next((p for p in needing if p["local_shortage"]), None)
    check("patients with local shortage found", short is not None)
    if short:
        _, coord = call("GET", f"/coordination/patients/{short['patient_id']}")
        cands = [c for n in coord["needs"] if n["local_shortage"] for c in n["candidates"]]
        check("other hospitals recommended with reasons", bool(cands) and all(c["reasons"] for c in cands))
    _, search = call("GET", "/coordination/search?hospital_id=1&need_type=ICU%20Bed&quantity=1")
    check("ICU capacity search from hospital 1 returns candidates", len(search["candidates"]) > 0)

    print("\n6. Reports & demand forecast")
    _, report = call("GET", "/reports/summary")
    check("report sections present", "allocation_history" in report and "shortages" in report)
    check("allocation history recorded", len(report["allocation_history"]) > 0)
    st, pred = call("GET", "/prediction/live")
    check("live forecast of our own hospitals is served by the trained model",
          st == 200 and pred.get("is_demo") is False and len(pred.get("hospitals", [])) > 0, st)

    print(f"\nResult: {passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
