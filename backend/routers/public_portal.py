"""Public website routes: college details, fee session lookup by register number, QR checkout & immediate e-receipt."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from database import get_db
from models import College, Fee, Student
from schemas import (
    CreateOrderRequest,
    PublicCollegeOut,
    PublicCollegesResponse,
    PublicCreateQrOrderRequest,
    PublicFeeLookupOut,
    PublicQrOrderResponse,
    PublicVerifyPaymentRequest,
    VerifyPaymentRequest,
    VerifyPaymentResponse,
)
from services import payment_service, qr_service, receipt_service

router = APIRouter(prefix="/api/v1/public", tags=["Public Fee Website"])


@router.get("/colleges", response_model=PublicCollegesResponse)
def get_public_colleges(db: Session = Depends(get_db)) -> PublicCollegesResponse:
    """List active colleges with public bank/UPI details and available fee sessions."""
    colleges = (
        db.query(College)
        .filter(College.is_active.is_(True))
        .order_by(College.name.asc())
        .all()
    )
    session_rows = db.query(Fee.academic_year).distinct().order_by(Fee.academic_year.desc()).all()
    sessions = [row[0] for row in session_rows if row[0]]
    if "2026-2027" not in sessions:
        sessions.insert(0, "2026-2027")

    return PublicCollegesResponse(colleges=colleges, sessions=sessions)


@router.get("/lookup", response_model=PublicFeeLookupOut)
def lookup_student_fee_session(
    college_id: int = Query(..., gt=0),
    roll_number: str = Query(..., min_length=1, max_length=50),
    academic_year: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> PublicFeeLookupOut:
    """Look up a student by Register Number inside a college and return fee session details."""
    college = (
        db.query(College)
        .filter(College.id == college_id, College.is_active.is_(True))
        .first()
    )
    if not college:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected college was not found or is inactive.",
        )

    normalized_roll = roll_number.strip().upper()
    student = (
        db.query(Student)
        .filter(
            Student.college_id == college_id,
            Student.roll_number == normalized_roll,
            Student.is_active.is_(True),
        )
        .first()
    )
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No active student found with Register Number '{normalized_roll}' in {college.name}.",
        )

    fee_query = db.query(Fee).filter(
        Fee.college_id == college_id,
        Fee.student_id == student.id,
    )
    if academic_year and academic_year.strip() and academic_year.strip().lower() != "all":
        fee_query = fee_query.filter(Fee.academic_year == academic_year.strip())

    fees = fee_query.order_by(Fee.status.asc(), Fee.due_date.asc()).all()
    receipts = receipt_service.list_receipts_by_college(
        db, college_id, student_id=student.id
    )

    return PublicFeeLookupOut(
        college=college,
        student=student,
        academic_year=academic_year,
        fees=fees,
        receipts=receipts,
    )


@router.post(
    "/create-qr-order",
    response_model=PublicQrOrderResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_public_qr_order(
    payload: PublicCreateQrOrderRequest,
    db: Session = Depends(get_db),
) -> PublicQrOrderResponse:
    """Create a payment order and generate a scannable UPI/payment QR code."""
    college = (
        db.query(College)
        .filter(College.id == payload.college_id, College.is_active.is_(True))
        .first()
    )
    if not college:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="College not found or inactive.",
        )

    student = (
        db.query(Student)
        .filter(
            Student.college_id == college.id,
            Student.roll_number == payload.roll_number,
            Student.is_active.is_(True),
        )
        .first()
    )
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student register number not found in this college.",
        )

    order = payment_service.create_payment_order(
        db,
        college.id,
        CreateOrderRequest(fee_id=payload.fee_id, student_id=student.id),
        acting_student_id=student.id,
    )

    payee_upi = (college.upi_id or "").strip() or f"{college.code.lower()}fees@upi"
    upi_uri = qr_service.build_upi_payment_uri(
        upi_id=payee_upi,
        payee_name=college.bank_account_name or college.name,
        transaction_ref=order.order_id,
        note=f"{order.fee_title} - {student.roll_number}",
        amount=f"{order.amount:.2f}",
        currency=order.currency,
    )
    qr_image_data_url = qr_service.generate_qr_data_url(upi_uri)

    return PublicQrOrderResponse(
        payment_id=order.payment_id,
        mode=order.mode,
        key_id=order.key_id,
        order_id=order.order_id,
        amount=order.amount,
        amount_paise=order.amount_paise,
        currency=order.currency,
        upi_uri=upi_uri,
        qr_image_data_url=qr_image_data_url,
        college=PublicCollegeOut.from_orm(college)
        if hasattr(PublicCollegeOut, "from_orm") and not hasattr(PublicCollegeOut, "model_validate")
        else PublicCollegeOut.model_validate(college),
        student_name=student.full_name,
        roll_number=student.roll_number,
        student_email=student.email,
        fee_title=order.fee_title,
    )


@router.post("/verify-payment", response_model=VerifyPaymentResponse)
def verify_public_payment(
    payload: PublicVerifyPaymentRequest,
    db: Session = Depends(get_db),
) -> VerifyPaymentResponse:
    """Verify QR/Razorpay payment, mark fee paid, build PDF receipt, and send email."""
    student = (
        db.query(Student)
        .filter(
            Student.college_id == payload.college_id,
            Student.roll_number == payload.roll_number,
        )
        .first()
    )
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found in selected college.",
        )

    return payment_service.verify_and_complete_payment(
        db,
        payload.college_id,
        VerifyPaymentRequest(
            payment_id=payload.payment_id,
            gateway_order_id=payload.gateway_order_id,
            gateway_payment_id=payload.gateway_payment_id,
            gateway_signature=payload.gateway_signature,
            payment_method=payload.payment_method or "upi_qr",
        ),
        acting_student_id=student.id,
    )


@router.get("/receipts/{receipt_id}/download")
def download_public_receipt(
    receipt_id: int,
    college_id: int = Query(..., gt=0),
    roll_number: str = Query(..., min_length=1, max_length=50),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Download a PDF receipt after matching college_id and student register number."""
    receipt, _, student, _, _ = receipt_service.get_receipt_by_id(
        db, college_id, receipt_id
    )
    if student.roll_number != roll_number.strip().upper():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Register number does not match this e-receipt.",
        )
    pdf_path = receipt_service.get_receipt_pdf_path(db, college_id, receipt_id)
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=pdf_path.name,
    )
