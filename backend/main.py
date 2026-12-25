"""FastAPI backend entry point for the Multi-College Smart Fee Payment System."""

import os
import sys
from pathlib import Path
from typing import Dict

# Ensure backend/ is importable whether uvicorn is run from root or backend/
BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import get_cors_origins, init_db, parse_bool
from routers import auth, colleges, fees, health, payments, public_portal, receipts, students

APP_NAME = os.getenv("APP_NAME", "Multi-College Smart Fee Payment System")
APP_VERSION = os.getenv("APP_VERSION", "0.2.0")
DEBUG = parse_bool(os.getenv("DEBUG", "true"), default=True)

app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    debug=DEBUG,
    description=(
        "Backend API for multi-college fee management, student portals, "
        "Razorpay payments, ReportLab e-receipts, and SMTP email notifications."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
)

cors_origins = get_cors_origins()
if cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


@app.on_event("startup")
def on_startup() -> None:
    """Optionally auto-create MySQL tables when AUTO_CREATE_TABLES=true."""
    if parse_bool(os.getenv("AUTO_CREATE_TABLES", "false"), default=False):
        init_db()


# Register API routers
app.include_router(health.router)
app.include_router(public_portal.router)
app.include_router(auth.router)
app.include_router(colleges.router)
app.include_router(students.router)
app.include_router(fees.router)
app.include_router(payments.router)
app.include_router(receipts.router)


@app.get("/", tags=["Root"])
def read_root() -> Dict[str, str]:
    """Root endpoint returning basic backend information."""
    return {
        "message": f"Welcome to {APP_NAME}",
        "version": APP_VERSION,
        "docs": "/docs",
        "health": "/health",
        "db_health": "/health/db",
    }
