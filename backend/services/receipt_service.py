"""Receipt service for viewing, downloading PDF e-receipts, and resending SMTP emails."""

from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from models import College, Fee, Payment, Receipt, Student
from schemas import ReceiptDetailOut
from services.college_service import get_college_by_id
from services.email_service import send_receipt_email
from services.pdf_service import generate_receipt_pdf, get_receipts_directory


def _to_receipt_detail(
    receipt: Receipt,
    college: College,
    student: Student,
    payment: Payment,
    fee: Fee,
) -> ReceiptDetailOut:
    return ReceiptDetailOut(
        id=receipt.id,
        college_id=receipt.college_id,
        student_id=receipt.student_id,
        payment_id=receipt.payment_id,
        receipt_number=receipt.receipt_number,
        amount_paid=receipt.amount_paid,
        pdf_path=receipt.pdf_path,
        email_sent=receipt.email_sent,
        email_sent_at=receipt.email_sent_at,
        issued_at=receipt.issued_at,
        college_name=college.name,
        college_code=college.code,
        student_name=student.full_name,
        roll_number=student.roll_number,
        student_email=student.email,
        fee_title=fee.title,
        fee_category=fee.category,
        payment_method=payment.payment_method,
        gateway_payment_id=payment.gateway_payment_id,
    )


def list_receipts_by_college(
    db: Session,
    college_id: int,
    student_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 100,
) -> List[ReceiptDetailOut]:
    """List generated e-receipts scoped to a college (and optionally a student)."""
    get_college_by_id(db, college_id)

    query = (
        db.query(Receipt, College, Student, Payment, Fee)
        .join(College, Receipt.college_id == College.id)
        .join(Student, Receipt.student_id == Student.id)
        .join(Payment, Receipt.payment_id == Payment.id)
        .join(Fee, Payment.fee_id == Fee.id)
        .filter(Receipt.college_id == college_id)
    )
    if student_id is not None:
        query = query.filter(Receipt.student_id == student_id)

    rows = query.order_by(Receipt.id.desc()).offset(skip).limit(limit).all()
    return [
        _to_receipt_detail(receipt, college, student, payment, fee)
        for receipt, college, student, payment, fee in rows
    ]


def get_receipt_by_id(
    db: Session, college_id: int, receipt_id: int
) -> Tuple[Receipt, College, Student, Payment, Fee]:
    """Fetch a single receipt with joined details scoped to a college."""
    row = (
        db.query(Receipt, College, Student, Payment, Fee)
        .join(College, Receipt.college_id == College.id)
        .join(Student, Receipt.student_id == Student.id)
        .join(Payment, Receipt.payment_id == Payment.id)
        .join(Fee, Payment.fee_id == Fee.id)
        .filter(Receipt.id == receipt_id, Receipt.college_id == college_id)
        .first()
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Receipt {receipt_id} not found in college {college_id}.",
        )
    return row


def get_receipt_pdf_path(db: Session, college_id: int, receipt_id: int) -> Path:
    """Resolve the PDF file path safely inside RECEIPTS_DIR (regenerating if missing)."""
    receipt, college, student, payment, fee = get_receipt_by_id(
        db, college_id, receipt_id
    )
    receipts_dir = get_receipts_directory().resolve()
    candidate = (receipts_dir / f"{receipt.receipt_number}.pdf").resolve()

    if receipts_dir not in candidate.parents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid receipt file path.",
        )

    if not candidate.exists():
        candidate = generate_receipt_pdf(
            receipt_number=receipt.receipt_number,
            issued_at=receipt.issued_at,
            college_name=college.name,
            college_code=college.code,
            college_email=college.email,
            college_phone=college.phone or "",
            college_address=college.address or "",
            student_name=student.full_name,
            roll_number=student.roll_number,
            student_email=student.email,
            department=student.department,
            semester=student.semester,
            academic_year=student.academic_year,
            fee_title=fee.title,
            fee_category=fee.category,
            amount_paid=f"{receipt.amount_paid:.2f}",
            currency=payment.currency,
            payment_method=payment.payment_method or "razorpay",
            gateway_order_id=payment.gateway_order_id or "-",
            gateway_payment_id=payment.gateway_payment_id or "-",
        )

    return candidate


def resend_receipt_email(
    db: Session, college_id: int, receipt_id: int
) -> Tuple[bool, str]:
    """Resend an e-receipt PDF via SMTP and update delivery metadata."""
    receipt, college, student, payment, fee = get_receipt_by_id(
        db, college_id, receipt_id
    )
    pdf_path = get_receipt_pdf_path(db, college_id, receipt_id)

    sent, message = send_receipt_email(
        to_email=student.email,
        student_name=student.full_name,
        college_name=college.name,
        receipt_number=receipt.receipt_number,
        fee_title=fee.title,
        amount_paid=f"{receipt.amount_paid:.2f}",
        currency=payment.currency,
        pdf_path=pdf_path,
    )
    if sent:
        receipt.email_sent = True
        receipt.email_sent_at = datetime.now(timezone.utc)
        db.commit()
    return sent, message
