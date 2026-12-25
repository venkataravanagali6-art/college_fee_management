"""API routes for viewing, downloading PDF e-receipts, and resending emails."""

from typing import Dict, List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from database import get_db
from models import User
from schemas import ReceiptDetailOut, UserRole
from security import get_current_user, verify_college_access
from services import receipt_service, student_service

router = APIRouter(prefix="/api/v1/colleges/{college_id}/receipts", tags=["Receipts"])


def _assert_receipt_access(
    db: Session, current_user: User, college_id: int, receipt_student_id: int
) -> None:
    if current_user.role == UserRole.STUDENT.value:
        student = student_service.get_student_by_user(db, current_user.id)
        if receipt_student_id != student.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only access your own e-receipts.",
            )


@router.get("", response_model=List[ReceiptDetailOut])
def get_receipts(
    college_id: int,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[ReceiptDetailOut]:
    """List generated e-receipts for a college (students see only their own)."""
    verify_college_access(current_user, college_id)
    student_id = None
    if current_user.role == UserRole.STUDENT.value:
        student = student_service.get_student_by_user(db, current_user.id)
        student_id = student.id

    return receipt_service.list_receipts_by_college(
        db, college_id, student_id=student_id, skip=skip, limit=limit
    )


@router.get("/{receipt_id}", response_model=ReceiptDetailOut)
def get_receipt(
    college_id: int,
    receipt_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReceiptDetailOut:
    """Fetch a single e-receipt belonging to a specific college."""
    verify_college_access(current_user, college_id)
    receipt, college, student, payment, fee = receipt_service.get_receipt_by_id(
        db, college_id, receipt_id
    )
    _assert_receipt_access(db, current_user, college_id, receipt.student_id)
    return receipt_service._to_receipt_detail(receipt, college, student, payment, fee)


@router.get("/{receipt_id}/download")
def download_receipt_pdf(
    college_id: int,
    receipt_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Download the generated ReportLab PDF e-receipt."""
    verify_college_access(current_user, college_id)
    receipt, *_ = receipt_service.get_receipt_by_id(db, college_id, receipt_id)
    _assert_receipt_access(db, current_user, college_id, receipt.student_id)
    pdf_path = receipt_service.get_receipt_pdf_path(db, college_id, receipt_id)
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=pdf_path.name,
    )


@router.post("/{receipt_id}/resend-email")
def resend_receipt_email(
    college_id: int,
    receipt_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, object]:
    """Retry sending the e-receipt PDF email via SMTP."""
    verify_college_access(current_user, college_id)
    receipt, *_ = receipt_service.get_receipt_by_id(db, college_id, receipt_id)
    _assert_receipt_access(db, current_user, college_id, receipt.student_id)
    sent, message = receipt_service.resend_receipt_email(db, college_id, receipt_id)
    return {"email_sent": sent, "detail": message}
