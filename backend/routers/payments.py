"""API routes for Razorpay/demo payment order creation, verification, and history."""

from typing import List

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from database import get_db
from models import User
from schemas import (
    CreateOrderRequest,
    CreateOrderResponse,
    PaymentCreate,
    PaymentOut,
    StudentPayFeeSelectRequest,
    UserRole,
    VerifyPaymentRequest,
    VerifyPaymentResponse,
)
from security import get_current_user, require_roles, verify_college_access
from services import payment_service, student_service

router = APIRouter(prefix="/api/v1/colleges/{college_id}/payments", tags=["Payments"])


@router.post(
    "/create-order",
    response_model=CreateOrderResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_order(
    college_id: int,
    payload: CreateOrderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CreateOrderResponse:
    """Create a Razorpay order (or demo order if Razorpay keys are placeholders)."""
    verify_college_access(current_user, college_id)
    acting_student_id = None
    if current_user.role == UserRole.STUDENT.value:
        student = student_service.get_student_by_user(db, current_user.id)
        acting_student_id = student.id

    return payment_service.create_payment_order(
        db, college_id, payload, acting_student_id=acting_student_id
    )


@router.post(
    "/initiate-student-fee",
    response_model=CreateOrderResponse,
    status_code=status.HTTP_201_CREATED,
)
def initiate_student_fee_order(
    college_id: int,
    payload: StudentPayFeeSelectRequest,
    current_user: User = Depends(require_roles(UserRole.STUDENT.value)),
    db: Session = Depends(get_db),
) -> CreateOrderResponse:
    """Create a payment order from student-selected fee type and semester."""
    verify_college_access(current_user, college_id)
    student = student_service.get_student_by_user(db, current_user.id)
    return payment_service.create_order_from_student_selection(
        db=db,
        college_id=college_id,
        student_id=student.id,
        fee_type=payload.fee_type,
        semester=payload.semester,
        amount=payload.amount,
    )


@router.post("/verify", response_model=VerifyPaymentResponse)
def verify_payment(
    college_id: int,
    payload: VerifyPaymentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VerifyPaymentResponse:
    """Verify payment, mark fee paid, generate ReportLab PDF e-receipt, and email student."""
    verify_college_access(current_user, college_id)
    acting_student_id = None
    if current_user.role == UserRole.STUDENT.value:
        student = student_service.get_student_by_user(db, current_user.id)
        acting_student_id = student.id

    return payment_service.verify_and_complete_payment(
        db, college_id, payload, acting_student_id=acting_student_id
    )


@router.post("/draft", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def create_draft_payment(
    college_id: int,
    payload: PaymentCreate,
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN.value, UserRole.COLLEGE_ADMIN.value)
    ),
    db: Session = Depends(get_db),
) -> PaymentOut:
    """Create a local 'created' payment record (admin utility)."""
    verify_college_access(current_user, college_id)
    return payment_service.create_draft_payment(db, college_id, payload)


@router.get("", response_model=List[PaymentOut])
def get_payments(
    college_id: int,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[PaymentOut]:
    """List payment records for a college (students only see their own payments)."""
    verify_college_access(current_user, college_id)
    student_id = None
    if current_user.role == UserRole.STUDENT.value:
        student = student_service.get_student_by_user(db, current_user.id)
        student_id = student.id

    return payment_service.list_payments_by_college(
        db, college_id, student_id=student_id, skip=skip, limit=limit
    )
