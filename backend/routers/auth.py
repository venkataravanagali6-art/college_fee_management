"""Authentication, initial setup, and role management routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from database import get_db
from models import User
from schemas import (
    BootstrapSuperAdminRequest,
    CollegeAdminCreate,
    LoginRequest,
    SetupStatusResponse,
    StudentRegisterRequest,
    TokenResponse,
    UserRole,
    UserWithCollegeOut,
)
from security import create_access_token, get_current_user, require_roles
from services import auth_service

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.get("/setup-status", response_model=SetupStatusResponse)
def setup_status(db: Session = Depends(get_db)) -> SetupStatusResponse:
    """Check if Super Admin is configured and return active colleges for registration."""
    return auth_service.get_setup_status(db)


@router.post(
    "/bootstrap-super-admin",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def bootstrap_super_admin(
    payload: BootstrapSuperAdminRequest, db: Session = Depends(get_db)
) -> TokenResponse:
    """Create the very first Super Admin account when none exists."""
    user_out = auth_service.bootstrap_super_admin(db, payload)
    token = create_access_token({"sub": str(user_out.id), "role": user_out.role})
    return TokenResponse(access_token=token, user=user_out)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate any role (Super Admin, College Admin, Student) and issue JWT."""
    user = auth_service.authenticate_user(db, payload.email, payload.password)
    user_out = auth_service._build_user_with_college(db, user)
    token = create_access_token(
        {
            "sub": str(user.id),
            "role": user.role,
            "college_id": user.college_id,
        }
    )
    return TokenResponse(access_token=token, user=user_out)


@router.post(
    "/register-student",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_student(
    payload: StudentRegisterRequest, db: Session = Depends(get_db)
) -> TokenResponse:
    """Self-register a student account under a selected active college."""
    user_out = auth_service.register_student_account(db, payload)
    token = create_access_token(
        {
            "sub": str(user_out.id),
            "role": user_out.role,
            "college_id": user_out.college_id,
        }
    )
    return TokenResponse(access_token=token, user=user_out)


@router.get("/me", response_model=UserWithCollegeOut)
def read_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserWithCollegeOut:
    """Return the authenticated user's profile and college info."""
    return auth_service._build_user_with_college(db, current_user)


@router.post(
    "/college-admins",
    response_model=UserWithCollegeOut,
    status_code=status.HTTP_201_CREATED,
)
def create_college_admin(
    payload: CollegeAdminCreate,
    _: User = Depends(require_roles(UserRole.SUPER_ADMIN.value)),
    db: Session = Depends(get_db),
) -> UserWithCollegeOut:
    """Super Admin creates a College Admin account assigned to a college."""
    return auth_service.create_college_admin(db, payload)


@router.get("/college-admins", response_model=List[UserWithCollegeOut])
def list_college_admins(
    college_id: Optional[int] = Query(default=None, gt=0),
    _: User = Depends(require_roles(UserRole.SUPER_ADMIN.value)),
    db: Session = Depends(get_db),
) -> List[UserWithCollegeOut]:
    """Super Admin lists all College Admin accounts."""
    return auth_service.list_college_admins(db, college_id=college_id)
