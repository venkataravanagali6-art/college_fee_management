"""API routes for college-scoped fee records."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from database import get_db
from models import User
from schemas import (
    FeeBulkCreate,
    FeeCreate,
    FeeOut,
    FeeUpdate,
    FeeWithStudentOut,
    UserRole,
)
from security import get_current_user, require_roles, verify_college_access
from services import fee_service, student_service

router = APIRouter(prefix="/api/v1/colleges/{college_id}/fees", tags=["Fees"])


@router.post("", response_model=FeeOut, status_code=status.HTTP_201_CREATED)
def create_fee(
    college_id: int,
    payload: FeeCreate,
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN.value, UserRole.COLLEGE_ADMIN.value)
    ),
    db: Session = Depends(get_db),
) -> FeeOut:
    """Create a fee entry for a specific college."""
    verify_college_access(current_user, college_id)
    return fee_service.create_fee(db, college_id, payload)


@router.post("/bulk", response_model=List[FeeOut], status_code=status.HTTP_201_CREATED)
def create_bulk_fees(
    college_id: int,
    payload: FeeBulkCreate,
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN.value, UserRole.COLLEGE_ADMIN.value)
    ),
    db: Session = Depends(get_db),
) -> List[FeeOut]:
    """Assign a fee to all active students (or filtered department/semester) in a college."""
    verify_college_access(current_user, college_id)
    return fee_service.create_bulk_fees(db, college_id, payload)


@router.get("", response_model=List[FeeWithStudentOut])
def get_fees(
    college_id: int,
    student_id: Optional[int] = Query(default=None, gt=0),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=200, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[FeeWithStudentOut]:
    """List fee records for a specific college (students only see their own fees)."""
    verify_college_access(current_user, college_id)
    effective_student_id = student_id
    if current_user.role == UserRole.STUDENT.value:
        student = student_service.get_student_by_user(db, current_user.id)
        effective_student_id = student.id

    return fee_service.list_fees_by_college(
        db, college_id, student_id=effective_student_id, skip=skip, limit=limit
    )


@router.get("/{fee_id}", response_model=FeeOut)
def get_fee(
    college_id: int,
    fee_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FeeOut:
    """Fetch a single fee entry belonging to a specific college."""
    verify_college_access(current_user, college_id)
    fee = fee_service.get_fee_by_id(db, college_id, fee_id)
    if current_user.role == UserRole.STUDENT.value:
        student = student_service.get_student_by_user(db, current_user.id)
        if fee.student_id != student.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only view your own fee records.",
            )
    return fee


@router.patch("/{fee_id}", response_model=FeeOut)
def update_fee(
    college_id: int,
    fee_id: int,
    payload: FeeUpdate,
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN.value, UserRole.COLLEGE_ADMIN.value)
    ),
    db: Session = Depends(get_db),
) -> FeeOut:
    """Update a fee record scoped to a specific college."""
    verify_college_access(current_user, college_id)
    return fee_service.update_fee(db, college_id, fee_id, payload)


@router.delete("/{fee_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_fee(
    college_id: int,
    fee_id: int,
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN.value, UserRole.COLLEGE_ADMIN.value)
    ),
    db: Session = Depends(get_db),
) -> None:
    """Delete an unpaid fee record."""
    verify_college_access(current_user, college_id)
    fee_service.delete_fee(db, college_id, fee_id)
