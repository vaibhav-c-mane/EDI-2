"""FastAPI entry point.  Run from the backend folder:

    uvicorn app.main:app --reload --port 8000
"""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError

from app.config import settings
from app.exceptions import ServiceError
from app.routers import (
    alerts, ambulances, beds, coordination, dashboard, hospitals, meta, patients, prediction,
    reports, resources, staff,
)

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "End-semester build: operational modules use PostgreSQL; the Prediction Module serves a "
        "censoring-aware demand model trained on the synthetic daily dataset (see research/)."
    ),
)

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


for module in (meta, dashboard, hospitals, patients, beds, staff, ambulances, resources, alerts,
               coordination, reports, prediction):
    app.include_router(module.router)


@app.get("/", tags=["Meta"])
def root():
    return {"message": settings.APP_NAME, "docs": "/docs", "health": "/api/health"}
