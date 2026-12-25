"""API routes for college-scoped student management."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from database import get_db
from models import User
from schemas import StudentCreate, StudentOut, StudentUpdate, UserRole
from security import get_current_user, require_roles, verify_college_access
from services import student_service

router = APIRouter(prefix="/api/v1/colleges/{college_id}/students", tags=["Students"])


@router.post("", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
def add_student(
    college_id: int,
    payload: StudentCreate,
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN.value, UserRole.COLLEGE_ADMIN.value)
    ),
    db: Session = Depends(get_db),
) -> StudentOut:
    """Create a student inside the specified college."""
    verify_college_access(current_user, college_id)
    return student_service.create_student(db, college_id, payload)


@router.get("", response_model=List[StudentOut])
def get_students(
    college_id: int,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN.value, UserRole.COLLEGE_ADMIN.value)
    ),
    db: Session = Depends(get_db),
) -> List[StudentOut]:
    """List students belonging to a specific college."""
    verify_college_access(current_user, college_id)
    return student_service.list_students_by_college(db, college_id, skip=skip, limit=limit)


@router.get("/me", response_model=StudentOut)
def get_my_student_profile(
    college_id: int,
    current_user: User = Depends(require_roles(UserRole.STUDENT.value)),
    db: Session = Depends(get_db),
) -> StudentOut:
    """Return the logged-in student's profile inside their college."""
    verify_college_access(current_user, college_id)
    return student_service.get_student_by_user(db, current_user.id)


@router.get("/{student_id}", response_model=StudentOut)
def get_student(
    college_id: int,
    student_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentOut:
    """Fetch a single student scoped to a specific college."""
    verify_college_access(current_user, college_id)
    student = student_service.get_student_by_id(db, college_id, student_id)
    if (
        current_user.role == UserRole.STUDENT.value
        and student.user_id != current_user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only view your own student profile.",
        )
    return student


@router.patch("/{student_id}", response_model=StudentOut)
def update_student(
    college_id: int,
    student_id: int,
    payload: StudentUpdate,
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN.value, UserRole.COLLEGE_ADMIN.value)
    ),
    db: Session = Depends(get_db),
) -> StudentOut:
    """Update student profile fields scoped to a specific college."""
    verify_college_access(current_user, college_id)
    return student_service.update_student(db, college_id, student_id, payload)
