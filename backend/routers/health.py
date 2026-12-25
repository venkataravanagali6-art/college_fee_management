"""Health-check routes for the FastAPI application and MySQL connection."""

import os

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from database import check_database_connection
from schemas import DatabaseHealthResponse, HealthResponse, dump_model

router = APIRouter(tags=["Health"])


def _build_health_payload() -> HealthResponse:
    return HealthResponse(
        status="ok",
        app_name=os.getenv("APP_NAME", "Multi-College Smart Fee Payment System"),
        version=os.getenv("APP_VERSION", "0.2.0"),
        environment=os.getenv("APP_ENV", "development"),
    )


def _build_db_health_response() -> JSONResponse:
    db_name = os.getenv("MYSQL_DB", "college_fee_db")
    is_connected, message = check_database_connection()
    payload = DatabaseHealthResponse(
        status="ok" if is_connected else "error",
        database=db_name,
        detail=message,
    )
    status_code = (
        status.HTTP_200_OK
        if is_connected
        else status.HTTP_503_SERVICE_UNAVAILABLE
    )
    return JSONResponse(status_code=status_code, content=dump_model(payload))


@router.get("/health", response_model=HealthResponse, summary="Basic API health check")
@router.get("/api/v1/health", response_model=HealthResponse, summary="API v1 health check")
def health_check() -> HealthResponse:
    """Return service liveness details."""
    return _build_health_payload()


@router.get(
    "/health/db",
    response_model=DatabaseHealthResponse,
    summary="MySQL database health check",
)
@router.get(
    "/api/v1/health/db",
    response_model=DatabaseHealthResponse,
    summary="API v1 MySQL health check",
)
def database_health_check() -> JSONResponse:
    """Check whether the backend can connect to MySQL."""
    return _build_db_health_response()
