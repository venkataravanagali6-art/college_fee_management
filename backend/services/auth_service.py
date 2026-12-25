"""Authentication, initial Super Admin setup, and user account services."""

from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from models import College, Student, User
from schemas import (
    BootstrapSuperAdminRequest,
    CollegeAdminCreate,
    SetupStatusResponse,
    StudentRegisterRequest,
    UserRole,
    UserWithCollegeOut,
)
from security import hash_password, verify_password


def _build_user_with_college(db: Session, user: User) -> UserWithCollegeOut:
    """Attach college metadata and student_id to a User response."""
    college_name = None
    college_code = None
    student_id = None

    if user.college_id is not None:
        college = db.query(College).filter(College.id == user.college_id).first()
        if college:
            college_name = college.name
            college_code = college.code

    if user.role == UserRole.STUDENT.value:
        student = db.query(Student).filter(Student.user_id == user.id).first()
        if student:
            student_id = student.id

    return UserWithCollegeOut(
        id=user.id,
        college_id=user.college_id,
        full_name=user.full_name,
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        college_name=college_name,
        college_code=college_code,
        student_id=student_id,
    )


def get_setup_status(db: Session) -> SetupStatusResponse:
    """Return whether initial Super Admin exists and active colleges for registration."""
    super_admin_exists = (
        db.query(User.id)
        .filter(User.role == UserRole.SUPER_ADMIN.value)
        .first()
        is not None
    )
    active_colleges = (
        db.query(College)
        .filter(College.is_active.is_(True))
        .order_by(College.name.asc())
        .all()
    )
    return SetupStatusResponse(
        has_super_admin=super_admin_exists,
        colleges=active_colleges,
    )


def bootstrap_super_admin(
    db: Session, payload: BootstrapSuperAdminRequest
) -> UserWithCollegeOut:
    """Create the initial Super Admin only if none exists yet."""
    existing_super_admin = (
        db.query(User.id).filter(User.role == UserRole.SUPER_ADMIN.value).first()
    )
    if existing_super_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super Admin already exists. Initial setup is locked.",
        )

    existing_email = db.query(User.id).filter(User.email == payload.email).first()
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists.",
        )

    user = User(
        college_id=None,
        full_name=payload.full_name.strip(),
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role=UserRole.SUPER_ADMIN.value,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _build_user_with_college(db, user)


def authenticate_user(db: Session, email: str, password: str) -> User:
    """Validate email and password and return the active User."""
    user = db.query(User).filter(User.email == email.strip().lower()).first()
    if not user or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This user account has been deactivated.",
        )
    return user


def create_college_admin(
    db: Session, payload: CollegeAdminCreate
) -> UserWithCollegeOut:
    """Create a College Admin user assigned to an existing college."""
    college = db.query(College).filter(College.id == payload.college_id).first()
    if not college:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"College {payload.college_id} not found.",
        )

    existing = db.query(User.id).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists.",
        )

    user = User(
        college_id=college.id,
        full_name=payload.full_name.strip(),
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role=UserRole.COLLEGE_ADMIN.value,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _build_user_with_college(db, user)


def list_college_admins(
    db: Session, college_id: Optional[int] = None
) -> List[UserWithCollegeOut]:
    """List College Admin accounts (optionally filtered by college_id)."""
    query = db.query(User).filter(User.role == UserRole.COLLEGE_ADMIN.value)
    if college_id is not None:
        query = query.filter(User.college_id == college_id)
    users = query.order_by(User.id.desc()).all()
    return [_build_user_with_college(db, user) for user in users]


def register_student_account(
    db: Session, payload: StudentRegisterRequest
) -> UserWithCollegeOut:
    """Register a Student user and profile inside an active college."""
    college = (
        db.query(College)
        .filter(College.id == payload.college_id, College.is_active.is_(True))
        .first()
    )
    if not college:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected college was not found or is inactive.",
        )

    if db.query(User.id).filter(User.email == payload.email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    duplicate_roll = (
        db.query(Student.id)
        .filter(
            Student.college_id == college.id,
            Student.roll_number == payload.roll_number,
        )
        .first()
    )
    if duplicate_roll:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This roll number is already registered in the selected college.",
        )

    user = User(
        college_id=college.id,
        full_name=payload.full_name.strip(),
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role=UserRole.STUDENT.value,
        is_active=True,
    )
    db.add(user)
    db.flush()

    student = Student(
        college_id=college.id,
        user_id=user.id,
        roll_number=payload.roll_number,
        full_name=payload.full_name.strip(),
        email=payload.email,
        phone=payload.phone,
        department=payload.department.strip(),
        semester=payload.semester,
        academic_year=payload.academic_year.strip(),
        is_active=True,
    )
    db.add(student)
    db.commit()
    db.refresh(user)
    return _build_user_with_college(db, user)
