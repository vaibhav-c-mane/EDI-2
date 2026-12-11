"""Shared test setup.

The tests run against a SEPARATE, throw-away PostgreSQL database that is wiped and
re-seeded with the fictional demo data. They never touch the normal or online database:

    TEST_DATABASE_URL   default postgresql+psycopg2://healthcare_user:healthcare_pass@localhost:5432/healthcare_test

Create it once (PowerShell, project root):
    psql -U postgres -c "CREATE DATABASE healthcare_test OWNER healthcare_user"
Then, in backend/:  python -m pytest
"""
import os

TEST_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg2://healthcare_user:healthcare_pass@localhost:5432/healthcare_test",
)
_db_name = TEST_URL.rsplit("/", 1)[-1].split("?")[0]
if "test" not in _db_name or "neon" in TEST_URL:
    raise SystemExit(f"Refusing to run tests on '{_db_name}': the tests wipe the database. "
                     "Use a local database whose name contains 'test'.")

# Must be set BEFORE the app is imported (settings are read at import time).
os.environ["DATABASE_URL"] = TEST_URL
os.environ["LIVE_WAIT_CLOCK"] = "false"
os.environ["FORECAST_WARMUP"] = "false"
os.environ["AUTH_ENABLED"] = "true"
os.environ["ADMIN_USERNAME"] = "admin"
os.environ["ADMIN_PASSWORD"] = "test-admin-pass"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.routers.auth import ensure_admin  # noqa: E402
from app.seed import seed_database  # noqa: E402

ADMIN_PASSWORD = "test-admin-pass"


def reset_database() -> None:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        ensure_admin(db, "admin", ADMIN_PASSWORD)
        seed_database(db)


@pytest.fixture(scope="session", autouse=True)
def _seeded():
    reset_database()
    yield


@pytest.fixture()
def fresh_db():
    """For tests that change a lot of data: start from the demo data again."""
    reset_database()
    yield


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def login(client, username="admin", password=ADMIN_PASSWORD) -> dict:
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def admin(client):
    return login(client)
