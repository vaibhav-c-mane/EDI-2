"""FastAPI entry point.  Run from the backend folder:

    uvicorn app.main:app --reload --port 8000
"""
import os
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError

from app.config import settings
from app.exceptions import ServiceError
from app.routers import (
    alerts, ambulances, auth, beds, coordination, dashboard, hospitals, meta, patients, prediction,
    reports, resources, staff,
)
from app.security import decode_token

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "End-semester build: operational modules use PostgreSQL; the Prediction Module serves a "
        "censoring-aware demand model trained on the synthetic daily dataset (see research/)."
    ),
)

@app.on_event("startup")
def create_new_tables() -> None:
    """Create tables added after the first install (e.g. daily_census) without touching data."""
    try:
        import app.models  # noqa: F401
        from app.database import Base, engine
        Base.metadata.create_all(bind=engine, checkfirst=True)
    except Exception as exc:  # database down: the per-request handlers report it
        print(f"[startup] could not create missing tables: {exc}")


@app.on_event("startup")
def start_live_wait_clock() -> None:
    """Waiting patients' waiting time goes up with real time (services/wait_clock.py)."""
    if settings.LIVE_WAIT_CLOCK:
        from app.services.wait_clock import start_wait_clock
        start_wait_clock()


@app.on_event("startup")
def start_forecast_refresher() -> None:
    """Keep the live forecast warm in the background, so the Beds page's live suggestions can
    look ahead (boomerang risk) without waiting for the model. FORECAST_WARMUP=false disables."""
    if os.getenv("FORECAST_WARMUP", "true").lower() != "false":
        from app.services.coordination_service import start_forecast_refresher as start
        start()


# Paths reachable without logging in.
PUBLIC_PATHS = {"/api/health", "/api/auth/login", "/api/auth/demo"}
READ_METHODS = {"GET", "HEAD", "OPTIONS"}
# POST routes that only calculate and save nothing, so viewers (and demo guests) may use them.
VIEWER_SAFE_POSTS = {"/api/patients/priority-preview"}


@app.middleware("http")
async def require_login(request: Request, call_next):
    """Every /api route needs a valid token; viewers may only read. Registered BEFORE the
    CORS middleware so that CORS headers are also added to 401/403 responses."""
    path = request.url.path
    if (not settings.AUTH_ENABLED or request.method == "OPTIONS" or not path.startswith("/api")
            or path in PUBLIC_PATHS):
        return await call_next(request)
    header = request.headers.get("authorization", "")
    token = header[7:] if header.lower().startswith("bearer ") else request.query_params.get("token", "")
    payload = decode_token(token) if token else None
    if payload is None:
        return JSONResponse(status_code=401, content={"detail": "Please log in (missing or expired token)."})
    if (payload.get("role") == "viewer" and request.method not in READ_METHODS
            and not (request.method == "POST" and path in VIEWER_SAFE_POSTS)):
        return JSONResponse(status_code=403, content={
            "detail": "This is a view-only account, so changes are turned off. Everything else works."})
    request.state.user = payload
    response = await call_next(request)
    if (request.method not in READ_METHODS and response.status_code < 400
            and path not in VIEWER_SAFE_POSTS):
        # Audit trail: who changed what, and when (services/activity_service.py).
        from starlette.concurrency import run_in_threadpool
        from app.services.activity_service import record
        await run_in_threadpool(record, payload.get("sub", "?"), payload.get("role", "?"),
                                request.method, path, response.status_code)
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(ServiceError)
async def service_error_handler(_: Request, exc: ServiceError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(IntegrityError)
async def integrity_error_handler(_: Request, exc: IntegrityError):
    detail = str(exc.orig).splitlines()[0] if exc.orig else str(exc)
    return JSONResponse(status_code=409, content={"detail": f"Database constraint violated: {detail}"})


@app.exception_handler(OperationalError)
async def db_down_handler(_: Request, exc: OperationalError):
    return JSONResponse(status_code=503, content={
        "detail": "Cannot reach PostgreSQL. Check that the service is running and DATABASE_URL in .env is correct."
    })


@app.exception_handler(ProgrammingError)
async def schema_missing_handler(_: Request, exc: ProgrammingError):
    return JSONResponse(status_code=500, content={
        "detail": "Database query failed (tables may be missing). Run: python -m app.init_db --reset --seed. "
                  f"Details: {str(exc.orig).splitlines()[0] if exc.orig else exc}"
    })


for module in (auth, meta, dashboard, hospitals, patients, beds, staff, ambulances, resources, alerts,
               coordination, reports, prediction):
    app.include_router(module.router)


@app.get("/", tags=["Meta"])
def root():
    return {"message": settings.APP_NAME, "docs": "/docs", "health": "/api/health"}
