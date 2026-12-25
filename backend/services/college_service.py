"""Service layer for multi-college tenant management and dashboard stats."""

from decimal import Decimal
from typing import List

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from models import College, Fee, Payment, Student, User
from schemas import (
    CollegeAdminStats,
    CollegeCreate,
    CollegeUpdate,
    SuperAdminStats,
    UserRole,
    dump_model,
)


def create_college(db: Session, payload: CollegeCreate) -> College:
    """Register a new college after verifying its code is unique."""
    existing = db.query(College).filter(College.code == payload.code).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"College with code '{payload.code}' already exists.",
        )

    college = College(**dump_model(payload))
    db.add(college)
    db.commit()
    db.refresh(college)
    return college


def list_colleges(db: Session, skip: int = 0, limit: int = 100) -> List[College]:
    """Return a paginated list of colleges."""
    return db.query(College).order_by(College.id.asc()).offset(skip).limit(limit).all()


def get_college_by_id(db: Session, college_id: int) -> College:
    """Fetch a single college by ID or raise 404."""
    college = db.query(College).filter(College.id == college_id).first()
    if not college:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"College with id {college_id} not found.",
        )
    return college


def update_college(db: Session, college_id: int, payload: CollegeUpdate) -> College:
    """Update basic details or active status for an existing college."""
    college = get_college_by_id(db, college_id)
    updates = dump_model(payload, exclude_unset=True)
    for field, value in updates.items():
        setattr(college, field, value)

    db.commit()
    db.refresh(college)
    return college


def get_platform_stats(db: Session) -> SuperAdminStats:
    """Aggregate platform-wide statistics for the Super Admin dashboard."""
    total_colleges = db.query(func.count(College.id)).scalar() or 0
    active_colleges = (
        db.query(func.count(College.id)).filter(College.is_active.is_(True)).scalar()
        or 0
    )
    total_college_admins = (
        db.query(func.count(User.id))
        .filter(User.role == UserRole.COLLEGE_ADMIN.value)
        .scalar()
        or 0
    )
    total_students = db.query(func.count(Student.id)).scalar() or 0
    total_fees_count = db.query(func.count(Fee.id)).scalar() or 0
    total_payments_success = (
        db.query(func.count(Payment.id)).filter(Payment.status == "success").scalar()
        or 0
    )
    total_revenue = db.query(func.coalesce(func.sum(Payment.amount), 0)).filter(
        Payment.status == "success"
    ).scalar() or Decimal("0.00")

    return SuperAdminStats(
        total_colleges=total_colleges,
        active_colleges=active_colleges,
        total_college_admins=total_college_admins,
        total_students=total_students,
        total_fees_count=total_fees_count,
        total_payments_success=total_payments_success,
        total_revenue=Decimal(str(total_revenue)),
    )


def get_college_stats(db: Session, college_id: int) -> CollegeAdminStats:
    """Aggregate statistics scoped to a single college."""
    college = get_college_by_id(db, college_id)

    total_students = (
        db.query(func.count(Student.id))
        .filter(Student.college_id == college_id)
        .scalar()
        or 0
    )
    pending_fees_count = (
        db.query(func.count(Fee.id))
        .filter(Fee.college_id == college_id, Fee.status == "pending")
        .scalar()
        or 0
    )
    pending_fees_amount = db.query(func.coalesce(func.sum(Fee.amount), 0)).filter(
        Fee.college_id == college_id, Fee.status == "pending"
    ).scalar() or Decimal("0.00")
    paid_fees_count = (
        db.query(func.count(Fee.id))
        .filter(Fee.college_id == college_id, Fee.status == "paid")
        .scalar()
        or 0
    )
    total_collected = db.query(func.coalesce(func.sum(Payment.amount), 0)).filter(
        Payment.college_id == college_id, Payment.status == "success"
    ).scalar() or Decimal("0.00")

    return CollegeAdminStats(
        college_id=college.id,
        college_name=college.name,
        college_code=college.code,
        total_students=total_students,
        pending_fees_count=pending_fees_count,
        pending_fees_amount=Decimal(str(pending_fees_amount)),
        paid_fees_count=paid_fees_count,
        total_collected=Decimal(str(total_collected)),
    )
