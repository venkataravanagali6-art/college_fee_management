"""Service layer for college-scoped student operations."""

from typing import List

from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from models import Student, User
from schemas import StudentCreate, StudentUpdate, UserRole, dump_model
from security import hash_password
from services.college_service import get_college_by_id


def create_student(db: Session, college_id: int, payload: StudentCreate) -> Student:
    """Create a student inside a college, optionally creating their login account."""
    get_college_by_id(db, college_id)

    duplicate = (
        db.query(Student)
        .filter(
            Student.college_id == college_id,
            or_(
                Student.roll_number == payload.roll_number,
                Student.email == payload.email,
            ),
        )
        .first()
    )
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student with this roll number or email already exists in this college.",
        )

    user_id = None
    if payload.password:
        existing_user = db.query(User.id).filter(User.email == payload.email).first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A login account with this email already exists.",
            )
        user = User(
            college_id=college_id,
            full_name=payload.full_name.strip(),
            email=payload.email,
            hashed_password=hash_password(payload.password),
            role=UserRole.STUDENT.value,
            is_active=True,
        )
        db.add(user)
        db.flush()
        user_id = user.id

    student_data = dump_model(payload, exclude={"college_id", "password"})
    student = Student(college_id=college_id, user_id=user_id, **student_data)
    db.add(student)
    db.commit()
    db.refresh(student)
    return student


def list_students_by_college(
    db: Session, college_id: int, skip: int = 0, limit: int = 100
) -> List[Student]:
    """List students belonging only to the specified college."""
    get_college_by_id(db, college_id)
    return (
        db.query(Student)
        .filter(Student.college_id == college_id)
        .order_by(Student.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


def get_student_by_id(db: Session, college_id: int, student_id: int) -> Student:
    """Fetch a student by ID, ensuring they belong to the given college."""
    student = (
        db.query(Student)
        .filter(Student.id == student_id, Student.college_id == college_id)
        .first()
    )
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Student {student_id} not found in college {college_id}.",
        )
    return student


def get_student_by_user(db: Session, user_id: int) -> Student:
    """Fetch the Student profile linked to an authenticated user."""
    student = db.query(Student).filter(Student.user_id == user_id).first()
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found for this account.",
        )
    return student


def update_student(
    db: Session, college_id: int, student_id: int, payload: StudentUpdate
) -> Student:
    """Update student profile fields scoped to a college."""
    student = get_student_by_id(db, college_id, student_id)
    updates = dump_model(payload, exclude_unset=True)
    for field, value in updates.items():
        setattr(student, field, value)

    db.commit()
    db.refresh(student)
    return student
