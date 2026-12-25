"""Payment service supporting Razorpay orders, signature verification, PDF receipts, and SMTP email."""

import os
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import List, Optional, Tuple

import razorpay
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from models import College, Fee, Payment, Receipt, Student
from schemas import (
    CreateOrderRequest,
    CreateOrderResponse,
    PaymentCreate,
    ReceiptDetailOut,
    VerifyPaymentRequest,
    VerifyPaymentResponse,
)
from services.college_service import get_college_by_id
from services.email_service import send_receipt_email
from services.fee_service import get_fee_by_id
from services.pdf_service import generate_receipt_pdf
from services.qr_service import build_upi_payment_uri, generate_qr_data_url
from services.student_service import get_student_by_id


def _get_razorpay_credentials() -> Tuple[str, str]:
    """Read Razorpay key ID and secret strictly from environment variables."""
    key_id = os.getenv("RAZORPAY_KEY_ID", "").strip()
    key_secret = os.getenv("RAZORPAY_KEY_SECRET", "").strip()
    return key_id, key_secret


def is_razorpay_configured() -> bool:
    """Return True when real Razorpay API keys are configured in .env."""
    key_id, key_secret = _get_razorpay_credentials()
    return (
        key_id.startswith("rzp_")
        and key_id != "rzp_test_your_key_id_here"
        and bool(key_secret)
        and key_secret != "your_razorpay_key_secret_here"
    )


def create_draft_payment(db: Session, college_id: int, payload: PaymentCreate) -> Payment:
    """Create a pending local payment record without calling any external gateway."""
    get_college_by_id(db, college_id)
    get_student_by_id(db, college_id, payload.student_id)
    fee = get_fee_by_id(db, college_id, payload.fee_id)

    if fee.student_id is not None and fee.student_id != payload.student_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This fee is assigned to a different student.",
        )

    payment = Payment(
        college_id=college_id,
        student_id=payload.student_id,
        fee_id=payload.fee_id,
        amount=payload.amount,
        currency=payload.currency.upper(),
        payment_method=payload.payment_method,
        status="created",
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)
    return payment


def create_payment_order(
    db: Session,
    college_id: int,
    payload: CreateOrderRequest,
    acting_student_id: Optional[int] = None,
) -> CreateOrderResponse:
    """Create a Razorpay order (or local demo order when Razorpay keys are placeholders)."""
    college = get_college_by_id(db, college_id)
    fee = get_fee_by_id(db, college_id, payload.fee_id)

    if fee.status == "paid":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This fee has already been paid.",
        )
    if fee.status == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cancelled fees cannot be paid.",
        )

    target_student_id = acting_student_id or payload.student_id or fee.student_id
    if not target_student_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="student_id is required to initiate payment.",
        )

    if fee.student_id is not None and fee.student_id != target_student_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot pay a fee assigned to another student.",
        )

    student = get_student_by_id(db, college_id, target_student_id)
    amount_paise = int(round(float(fee.amount) * 100))

    if is_razorpay_configured():
        key_id, key_secret = _get_razorpay_credentials()
        client = razorpay.Client(auth=(key_id, key_secret))
        order_data = client.order.create(
            {
                "amount": amount_paise,
                "currency": "INR",
                "receipt": f"fee_{fee.id}_stu_{student.id}_{uuid.uuid4().hex[:6]}",
                "notes": {
                    "college_id": str(college.id),
                    "college_code": college.code,
                    "student_id": str(student.id),
                    "fee_id": str(fee.id),
                },
            }
        )
        gateway_order_id = order_data["id"]
        mode = "razorpay"
    else:
        key_id = None
        gateway_order_id = f"order_demo_{uuid.uuid4().hex[:14]}"
        mode = "demo"

    payment = Payment(
        college_id=college.id,
        student_id=student.id,
        fee_id=fee.id,
        amount=fee.amount,
        currency="INR",
        payment_method="razorpay",
        gateway_order_id=gateway_order_id,
        status="created",
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    payee_upi = (college.upi_id or "").strip() or f"{college.code.lower()}fees@upi"
    upi_uri = build_upi_payment_uri(
        upi_id=payee_upi,
        payee_name=college.bank_account_name or college.name,
        transaction_ref=gateway_order_id,
        note=f"{fee.title} - {student.roll_number}",
        amount=f"{fee.amount:.2f}",
        currency="INR",
    )
    qr_image_data_url = generate_qr_data_url(upi_uri)

    return CreateOrderResponse(
        payment_id=payment.id,
        mode=mode,
        key_id=key_id,
        order_id=gateway_order_id,
        amount=fee.amount,
        amount_paise=amount_paise,
        currency="INR",
        college_name=college.name,
        college_code=college.code,
        college_upi_id=payee_upi,
        bank_name=college.bank_name,
        bank_account_name=college.bank_account_name,
        bank_account_number=college.bank_account_number,
        bank_ifsc=college.bank_ifsc,
        upi_uri=upi_uri,
        qr_image_data_url=qr_image_data_url,
        fee_title=fee.title,
        student_name=student.full_name,
        roll_number=student.roll_number,
        student_email=student.email,
        student_phone=student.phone,
    )


FEE_TYPE_LABELS = {
    "exam": ("Exam Fee", "exam"),
    "exam_fee": ("Exam Fee", "exam"),
    "college": ("College Fee", "tuition"),
    "college_fee": ("College Fee", "tuition"),
    "tuition": ("College Fee", "tuition"),
    "hostel": ("Hostel Fee", "hostel"),
    "hostel_fee": ("Hostel Fee", "hostel"),
}


def create_order_from_student_selection(
    *,
    db: Session,
    college_id: int,
    student_id: int,
    fee_type: str,
    semester: int,
    amount: Optional[Decimal] = None,
) -> CreateOrderResponse:
    """Find a matching pending fee or create one for student-selected fee type & semester."""
    student = get_student_by_id(db, college_id, student_id)
    normalized_type = fee_type.strip().lower().replace(" ", "_")
    label, category = FEE_TYPE_LABELS.get(
        normalized_type, (fee_type.strip().title(), normalized_type)
    )

    candidate_categories = {category, normalized_type}
    if category == "tuition":
        candidate_categories.update({"college", "college_fee", "tuition"})
    if category == "exam":
        candidate_categories.update({"exam", "exam_fee"})
    if category == "hostel":
        candidate_categories.update({"hostel", "hostel_fee"})

    pending_fees = (
        db.query(Fee)
        .filter(
            Fee.college_id == college_id,
            Fee.student_id == student_id,
            Fee.status == "pending",
        )
        .order_by(Fee.id.desc())
        .all()
    )

    matching_fee = None
    sem_marker = f"sem {semester}"
    sem_marker_alt = f"semester {semester}"
    for f in pending_fees:
        cat_match = (f.category or "").strip().lower() in candidate_categories
        title_lower = (f.title or "").lower()
        if cat_match and (sem_marker in title_lower or sem_marker_alt in title_lower):
            matching_fee = f
            break

    if matching_fee is None:
        for f in pending_fees:
            if (f.category or "").strip().lower() in candidate_categories:
                matching_fee = f
                break

    if matching_fee is None:
        if amount is None or amount <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"No pending {label} is assigned for Semester {semester}. "
                    "Please enter the fee amount to proceed."
                ),
            )
        matching_fee = Fee(
            college_id=college_id,
            student_id=student.id,
            title=f"{label} - Semester {semester}",
            category=category,
            amount=amount,
            due_date=date.today() + timedelta(days=7),
            academic_year=student.academic_year,
            status="pending",
            description=f"Self-initiated {label} payment for Semester {semester}.",
        )
        db.add(matching_fee)
        db.commit()
        db.refresh(matching_fee)

    return create_payment_order(
        db=db,
        college_id=college_id,
        payload=CreateOrderRequest(fee_id=matching_fee.id, student_id=student.id),
        acting_student_id=student.id,
    )


def verify_and_complete_payment(
    db: Session,
    college_id: int,
    payload: VerifyPaymentRequest,
    acting_student_id: Optional[int] = None,
) -> VerifyPaymentResponse:
    """Verify Razorpay signature (or demo checkout), mark fee paid, build PDF & send email."""
    payment = (
        db.query(Payment)
        .filter(Payment.id == payload.payment_id, Payment.college_id == college_id)
        .first()
    )
    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment record not found for this college.",
        )

    if acting_student_id is not None and payment.student_id != acting_student_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot verify another student's payment.",
        )

    if payment.gateway_order_id != payload.gateway_order_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Order ID mismatch.",
        )

    if payment.status == "success":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This payment has already been verified.",
        )

    is_demo_order = (payment.gateway_order_id or "").startswith("order_demo_")
    if is_razorpay_configured() and not is_demo_order:
        if not payload.gateway_payment_id or not payload.gateway_signature:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Razorpay payment_id and signature are required.",
            )
        key_id, key_secret = _get_razorpay_credentials()
        client = razorpay.Client(auth=(key_id, key_secret))
        try:
            client.utility.verify_payment_signature(
                {
                    "razorpay_order_id": payload.gateway_order_id,
                    "razorpay_payment_id": payload.gateway_payment_id,
                    "razorpay_signature": payload.gateway_signature,
                }
            )
        except Exception:
            payment.status = "failed"
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Razorpay payment signature verification failed.",
            )
        gateway_payment_id = payload.gateway_payment_id
        gateway_signature = payload.gateway_signature
    else:
        if not is_demo_order:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Razorpay keys are not configured for live verification.",
            )
        gateway_payment_id = payload.gateway_payment_id or f"pay_demo_{uuid.uuid4().hex[:14]}"
        gateway_signature = payload.gateway_signature or "demo_verified"

    college = get_college_by_id(db, college_id)
    student = get_student_by_id(db, college_id, payment.student_id)
    fee = get_fee_by_id(db, college_id, payment.fee_id)

    now_utc = datetime.now(timezone.utc)
    payment.gateway_payment_id = gateway_payment_id
    payment.gateway_signature = gateway_signature
    payment.payment_method = payload.payment_method or payment.payment_method or "razorpay"
    payment.status = "success"
    payment.paid_at = now_utc
    fee.status = "paid"

    receipt_number = f"RCPT-{college.code}-{now_utc.year}-{payment.id:05d}"

    pdf_path = generate_receipt_pdf(
        receipt_number=receipt_number,
        issued_at=now_utc,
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
        amount_paid=f"{payment.amount:.2f}",
        currency=payment.currency,
        payment_method=payment.payment_method,
        gateway_order_id=payment.gateway_order_id,
        gateway_payment_id=gateway_payment_id,
    )

    receipt = Receipt(
        college_id=college.id,
        student_id=student.id,
        payment_id=payment.id,
        receipt_number=receipt_number,
        amount_paid=payment.amount,
        pdf_path=f"backend/receipts/{pdf_path.name}",
        email_sent=False,
    )
    db.add(receipt)
    db.commit()
    db.refresh(payment)
    db.refresh(receipt)

    email_sent, email_status = send_receipt_email(
        to_email=student.email,
        student_name=student.full_name,
        college_name=college.name,
        receipt_number=receipt.receipt_number,
        fee_title=fee.title,
        amount_paid=f"{payment.amount:.2f}",
        currency=payment.currency,
        pdf_path=pdf_path,
    )
    if email_sent:
        receipt.email_sent = True
        receipt.email_sent_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(receipt)

    receipt_detail = ReceiptDetailOut(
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

    return VerifyPaymentResponse(
        message="Payment verified and official e-receipt generated.",
        email_status=email_status,
        payment=payment,
        receipt=receipt_detail,
    )


def list_payments_by_college(
    db: Session,
    college_id: int,
    student_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 100,
) -> List[Payment]:
    """List payment records scoped to a college (optionally filtered by student_id)."""
    get_college_by_id(db, college_id)
    query = db.query(Payment).filter(Payment.college_id == college_id)
    if student_id is not None:
        query = query.filter(Payment.student_id == student_id)
    return query.order_by(Payment.id.desc()).offset(skip).limit(limit).all()
