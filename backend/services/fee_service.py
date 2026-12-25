"""Service layer for college-scoped fee management."""

from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from models import Fee, Student
from schemas import FeeBulkCreate, FeeCreate, FeeUpdate, FeeWithStudentOut, dump_model
from services.college_service import get_college_by_id
from services.student_service import get_student_by_id


def create_fee(db: Session, college_id: int, payload: FeeCreate) -> Fee:
    """Create a fee record for a college (and verify student belongs to that college)."""
    get_college_by_id(db, college_id)

    if payload.student_id is not None:
        get_student_by_id(db, college_id, payload.student_id)

    fee_data = dump_model(payload, exclude={"college_id"})
    fee = Fee(college_id=college_id, **fee_data)
    db.add(fee)
    db.commit()
    db.refresh(fee)
    return fee


def create_bulk_fees(db: Session, college_id: int, payload: FeeBulkCreate) -> List[Fee]:
    """Assign a fee record to all matching active students in a college."""
    get_college_by_id(db, college_id)

    query = db.query(Student).filter(
        Student.college_id == college_id, Student.is_active.is_(True)
    )
    if payload.department:
        query = query.filter(Student.department == payload.department.strip())
    if payload.semester is not None:
        query = query.filter(Student.semester == payload.semester)

    students = query.all()
    if not students:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No matching active students found in this college for bulk fee assignment.",
        )

    created_fees: List[Fee] = []
    for student in students:
        fee = Fee(
            college_id=college_id,
            student_id=student.id,
            title=payload.title.strip(),
            category=payload.category.strip(),
            amount=payload.amount,
            due_date=payload.due_date,
            academic_year=payload.academic_year.strip(),
            status="pending",
            description=payload.description,
        )
        db.add(fee)
        created_fees.append(fee)

    db.commit()
    for fee in created_fees:
        db.refresh(fee)
    return created_fees


def list_fees_by_college(
    db: Session,
    college_id: int,
    student_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 200,
) -> List[FeeWithStudentOut]:
    """List fees for a specific college, enriched with student name and roll number."""
    get_college_by_id(db, college_id)

    query = (
        db.query(Fee, Student.full_name, Student.roll_number)
        .outerjoin(Student, Fee.student_id == Student.id)
        .filter(Fee.college_id == college_id)
    )
    if student_id is not None:
        query = query.filter(Fee.student_id == student_id)

    rows = query.order_by(Fee.id.desc()).offset(skip).limit(limit).all()
    results: List[FeeWithStudentOut] = []
    for fee, student_name, roll_number in rows:
        results.append(
            FeeWithStudentOut(
                id=fee.id,
                college_id=fee.college_id,
                student_id=fee.student_id,
                title=fee.title,
                category=fee.category,
                amount=fee.amount,
                due_date=fee.due_date,
                academic_year=fee.academic_year,
                status=fee.status,
                description=fee.description,
                created_at=fee.created_at,
                updated_at=fee.updated_at,
                student_name=student_name,
                student_roll_number=roll_number,
            )
        )
    return results


def get_fee_by_id(db: Session, college_id: int, fee_id: int) -> Fee:
    """Fetch a fee record scoped to a college."""
    fee = db.query(Fee).filter(Fee.id == fee_id, Fee.college_id == college_id).first()
    if not fee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Fee {fee_id} not found in college {college_id}.",
        )
    return fee


def update_fee(
    db: Session, college_id: int, fee_id: int, payload: FeeUpdate
) -> Fee:
    """Update a fee record scoped to a college."""
    fee = get_fee_by_id(db, college_id, fee_id)
    updates = dump_model(payload, exclude_unset=True)
    for field, value in updates.items():
        if field == "status" and value is not None:
            setattr(fee, field, value.value if hasattr(value, "value") else value)
        else:
            setattr(fee, field, value)

    db.commit()
    db.refresh(fee)
    return fee


def delete_fee(db: Session, college_id: int, fee_id: int) -> None:
    """Delete an unpaid fee record."""
    fee = get_fee_by_id(db, college_id, fee_id)
    if fee.status == "paid":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Paid fees cannot be deleted.",
        )
    db.delete(fee)
    db.commit()
