"""Health check endpoints for application and MySQL database."""

from typing import Dict

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.db.session import check_database_connection

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", summary="Application health check")
def health_check() -> Dict[str, str]:
    """Return basic application status without exposing sensitive config."""
    return {
        "status": "ok",
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
    }


@router.get("/db", summary="MySQL database connectivity check")
def database_health_check() -> JSONResponse:
    """Verify that the FastAPI backend can connect to MySQL."""
    is_connected, message = check_database_connection()
    if not is_connected:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "error",
                "database": settings.MYSQL_DB,
                "detail": message,
            },
        )

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "status": "ok",
            "database": settings.MYSQL_DB,
            "detail": message,
        },
    )
