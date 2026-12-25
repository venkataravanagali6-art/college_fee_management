"""API routes for managing multiple colleges and platform/college statistics."""

from typing import List

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from database import get_db
from models import User
from schemas import (
    CollegeAdminStats,
    CollegeBankDetailsUpdate,
    CollegeCreate,
    CollegeOut,
    CollegeUpdate,
    SuperAdminStats,
    UserRole,
)
from security import get_current_user, require_roles, verify_college_access
from services import college_service

router = APIRouter(prefix="/api/v1/colleges", tags=["Colleges"])


@router.get("/stats/platform", response_model=SuperAdminStats)
def platform_stats(
    _: User = Depends(require_roles(UserRole.SUPER_ADMIN.value)),
    db: Session = Depends(get_db),
) -> SuperAdminStats:
    """Super Admin dashboard summary across all colleges."""
    return college_service.get_platform_stats(db)


@router.post("", response_model=CollegeOut, status_code=status.HTTP_201_CREATED)
def register_college(
    payload: CollegeCreate,
    _: User = Depends(require_roles(UserRole.SUPER_ADMIN.value)),
    db: Session = Depends(get_db),
) -> CollegeOut:
    """Register a new college tenant (Super Admin only)."""
    return college_service.create_college(db, payload)


@router.get("", response_model=List[CollegeOut])
def get_colleges(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[CollegeOut]:
    """List colleges (all for Super Admin; own college for others)."""
    if current_user.role == UserRole.SUPER_ADMIN.value:
        return college_service.list_colleges(db, skip=skip, limit=limit)
    if current_user.college_id is None:
        return []
    return [college_service.get_college_by_id(db, current_user.college_id)]


@router.get("/{college_id}/stats", response_model=CollegeAdminStats)
def college_stats(
    college_id: int,
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN.value, UserRole.COLLEGE_ADMIN.value)
    ),
    db: Session = Depends(get_db),
) -> CollegeAdminStats:
    """Dashboard statistics for a specific college."""
    verify_college_access(current_user, college_id)
    return college_service.get_college_stats(db, college_id)


@router.get("/{college_id}", response_model=CollegeOut)
def get_college(
    college_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CollegeOut:
    """Get details of a specific college by ID."""
    verify_college_access(current_user, college_id)
    return college_service.get_college_by_id(db, college_id)


@router.patch("/{college_id}", response_model=CollegeOut)
def update_college(
    college_id: int,
    payload: CollegeUpdate,
    _: User = Depends(require_roles(UserRole.SUPER_ADMIN.value)),
    db: Session = Depends(get_db),
) -> CollegeOut:
    """Update an existing college's information (Super Admin only)."""
    return college_service.update_college(db, college_id, payload)


@router.patch("/{college_id}/bank-details", response_model=CollegeOut)
def update_college_bank_details(
    college_id: int,
    payload: CollegeBankDetailsUpdate,
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN.value, UserRole.COLLEGE_ADMIN.value)
    ),
    db: Session = Depends(get_db),
) -> CollegeOut:
    """Allow College Admin or Super Admin to update college bank & UPI details."""
    verify_college_access(current_user, college_id)
    college_update = CollegeUpdate(**payload.dict() if hasattr(payload, "dict") else payload.model_dump())
    return college_service.update_college(db, college_id, college_update)
