"""Pydantic schemas for request validation and API responses (Pydantic v1 & v2 compatible)."""

import re
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional, Set

import pydantic
from pydantic import BaseModel, Field

PYDANTIC_V2 = int(pydantic.__version__.split(".")[0]) >= 2

if PYDANTIC_V2:
    from pydantic import ConfigDict, field_validator
else:
    from pydantic import validator

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_email_format(value: str) -> str:
    """Validate basic email formatting without requiring extra runtime packages."""
    cleaned = value.strip().lower()
    if not EMAIL_PATTERN.match(cleaned):
        raise ValueError("Invalid email address format.")
    return cleaned


def dump_model(
    model: BaseModel,
    exclude_unset: bool = False,
    exclude: Optional[Set[str]] = None,
) -> Dict[str, Any]:
    """Serialize a Pydantic model cleanly across Pydantic v1 and v2."""
    if PYDANTIC_V2:
        return model.model_dump(exclude_unset=exclude_unset, exclude=exclude)
    return model.dict(exclude_unset=exclude_unset, exclude=exclude)


def _apply_validator(field_name: str):
    """Apply a field validator compatible with both Pydantic v1 and v2."""
    if PYDANTIC_V2:
        def decorator(func):
            return field_validator(field_name)(classmethod(func))
        return decorator

    def decorator(func):
        return validator(field_name, allow_reuse=True)(func)
    return decorator


class UserRole(str, Enum):
    """Supported user roles in the multi-college platform."""

    SUPER_ADMIN = "super_admin"
    COLLEGE_ADMIN = "college_admin"
    STUDENT = "student"


class FeeStatus(str, Enum):
    """Allowed statuses for student/college fee records."""

    PENDING = "pending"
    PAID = "paid"
    OVERDUE = "overdue"
    CANCELLED = "cancelled"


class PaymentStatus(str, Enum):
    """Allowed statuses for payment records."""

    CREATED = "created"
    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"
    REFUNDED = "refunded"


class ORMBaseModel(BaseModel):
    """Base response schema configured to read SQLAlchemy ORM attributes."""

    if PYDANTIC_V2:
        model_config = ConfigDict(from_attributes=True)
    else:
        class Config:
            orm_mode = True


# --- Health Schemas ---
class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    environment: str


class DatabaseHealthResponse(BaseModel):
    status: str
    database: str
    detail: str


# --- College Schemas ---
class CollegeBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    code: str = Field(..., min_length=2, max_length=50)
    email: str = Field(..., max_length=255)
    phone: Optional[str] = Field(default=None, max_length=30)
    address: Optional[str] = None
    upi_id: Optional[str] = Field(default=None, max_length=120)
    bank_name: Optional[str] = Field(default=None, max_length=150)
    bank_account_name: Optional[str] = Field(default=None, max_length=150)
    bank_account_number: Optional[str] = Field(default=None, max_length=50)
    bank_ifsc: Optional[str] = Field(default=None, max_length=20)

    @_apply_validator("code")
    def normalize_code(cls, value: str) -> str:
        return value.strip().upper()

    @_apply_validator("email")
    def validate_email(cls, value: str) -> str:
        return _validate_email_format(value)


class CollegeCreate(CollegeBase):
    pass


class CollegeUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    email: Optional[str] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=30)
    address: Optional[str] = None
    upi_id: Optional[str] = Field(default=None, max_length=120)
    bank_name: Optional[str] = Field(default=None, max_length=150)
    bank_account_name: Optional[str] = Field(default=None, max_length=150)
    bank_account_number: Optional[str] = Field(default=None, max_length=50)
    bank_ifsc: Optional[str] = Field(default=None, max_length=20)
    is_active: Optional[bool] = None

    @_apply_validator("email")
    def validate_optional_email(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return _validate_email_format(value)


class CollegeBankDetailsUpdate(BaseModel):
    upi_id: Optional[str] = Field(default=None, max_length=120)
    bank_name: Optional[str] = Field(default=None, max_length=150)
    bank_account_name: Optional[str] = Field(default=None, max_length=150)
    bank_account_number: Optional[str] = Field(default=None, max_length=50)
    bank_ifsc: Optional[str] = Field(default=None, max_length=20)


class CollegeOut(ORMBaseModel):
    id: int
    name: str
    code: str
    email: str
    phone: Optional[str]
    address: Optional[str]
    upi_id: Optional[str] = None
    bank_name: Optional[str] = None
    bank_account_name: Optional[str] = None
    bank_account_number: Optional[str] = None
    bank_ifsc: Optional[str] = None
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None


class PublicCollegeOut(ORMBaseModel):
    id: int
    name: str
    code: str
    email: str
    phone: Optional[str] = None
    address: Optional[str] = None
    upi_id: Optional[str] = None
    bank_name: Optional[str] = None
    bank_account_name: Optional[str] = None
    bank_account_number: Optional[str] = None
    bank_ifsc: Optional[str] = None


class CollegePublicOption(ORMBaseModel):
    id: int
    name: str
    code: str


# --- Auth & User Schemas ---
class SetupStatusResponse(BaseModel):
    has_super_admin: bool
    colleges: List[CollegePublicOption]


class BootstrapSuperAdminRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=6, max_length=72)

    @_apply_validator("email")
    def validate_email(cls, value: str) -> str:
        return _validate_email_format(value)


class LoginRequest(BaseModel):
    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=1, max_length=72)

    @_apply_validator("email")
    def validate_email(cls, value: str) -> str:
        return _validate_email_format(value)


class CollegeAdminCreate(BaseModel):
    college_id: int = Field(..., gt=0)
    full_name: str = Field(..., min_length=2, max_length=150)
    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=6, max_length=72)

    @_apply_validator("email")
    def validate_email(cls, value: str) -> str:
        return _validate_email_format(value)


class StudentRegisterRequest(BaseModel):
    college_id: int = Field(..., gt=0)
    roll_number: str = Field(..., min_length=1, max_length=50)
    full_name: str = Field(..., min_length=2, max_length=150)
    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=6, max_length=72)
    phone: Optional[str] = Field(default=None, max_length=30)
    department: str = Field(..., min_length=2, max_length=100)
    semester: int = Field(..., ge=1, le=12)
    academic_year: str = Field(..., min_length=4, max_length=20)

    @_apply_validator("roll_number")
    def normalize_roll(cls, value: str) -> str:
        return value.strip().upper()

    @_apply_validator("email")
    def validate_email(cls, value: str) -> str:
        return _validate_email_format(value)


class UserOut(ORMBaseModel):
    id: int
    college_id: Optional[int] = None
    full_name: str
    email: str
    role: str
    is_active: bool
    created_at: datetime


class UserWithCollegeOut(UserOut):
    college_name: Optional[str] = None
    college_code: Optional[str] = None
    student_id: Optional[int] = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserWithCollegeOut


# --- Student Schemas ---
class StudentBase(BaseModel):
    roll_number: str = Field(..., min_length=1, max_length=50)
    full_name: str = Field(..., min_length=2, max_length=150)
    email: str = Field(..., max_length=255)
    phone: Optional[str] = Field(default=None, max_length=30)
    department: str = Field(..., min_length=2, max_length=100)
    semester: int = Field(..., ge=1, le=12)
    academic_year: str = Field(..., min_length=4, max_length=20)

    @_apply_validator("roll_number")
    def normalize_roll(cls, value: str) -> str:
        return value.strip().upper()

    @_apply_validator("email")
    def validate_email(cls, value: str) -> str:
        return _validate_email_format(value)


class StudentCreate(StudentBase):
    college_id: Optional[int] = Field(default=None, gt=0)
    password: Optional[str] = Field(default=None, min_length=6, max_length=72)


class StudentUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    email: Optional[str] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=30)
    department: Optional[str] = Field(default=None, min_length=2, max_length=100)
    semester: Optional[int] = Field(default=None, ge=1, le=12)
    academic_year: Optional[str] = Field(default=None, min_length=4, max_length=20)
    is_active: Optional[bool] = None

    @_apply_validator("email")
    def validate_optional_email(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return _validate_email_format(value)


class StudentOut(ORMBaseModel):
    id: int
    college_id: int
    user_id: Optional[int] = None
    roll_number: str
    full_name: str
    email: str
    phone: Optional[str]
    department: str
    semester: int
    academic_year: str
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None


# --- Fee Schemas ---
class FeeBase(BaseModel):
    student_id: Optional[int] = Field(default=None, gt=0)
    title: str = Field(..., min_length=2, max_length=150)
    category: str = Field(..., min_length=2, max_length=80)
    amount: Decimal = Field(..., gt=0)
    due_date: date
    academic_year: str = Field(..., min_length=4, max_length=20)
    description: Optional[str] = None


class FeeCreate(FeeBase):
    college_id: Optional[int] = Field(default=None, gt=0)


class FeeBulkCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=150)
    category: str = Field(..., min_length=2, max_length=80)
    amount: Decimal = Field(..., gt=0)
    due_date: date
    academic_year: str = Field(..., min_length=4, max_length=20)
    department: Optional[str] = Field(default=None, max_length=100)
    semester: Optional[int] = Field(default=None, ge=1, le=12)
    description: Optional[str] = None


class FeeUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=150)
    category: Optional[str] = Field(default=None, min_length=2, max_length=80)
    amount: Optional[Decimal] = Field(default=None, gt=0)
    due_date: Optional[date] = None
    status: Optional[FeeStatus] = None
    description: Optional[str] = None


class FeeOut(ORMBaseModel):
    id: int
    college_id: int
    student_id: Optional[int]
    title: str
    category: str
    amount: Decimal
    due_date: date
    academic_year: str
    status: str
    description: Optional[str]
    created_at: datetime
    updated_at: Optional[datetime] = None


class FeeWithStudentOut(FeeOut):
    student_name: Optional[str] = None
    student_roll_number: Optional[str] = None


# --- Payment & Receipt Schemas ---
class PaymentCreate(BaseModel):
    student_id: int = Field(..., gt=0)
    fee_id: int = Field(..., gt=0)
    amount: Decimal = Field(..., gt=0)
    currency: str = Field(default="INR", min_length=3, max_length=10)
    payment_method: Optional[str] = Field(default="razorpay", max_length=50)


class CreateOrderRequest(BaseModel):
    fee_id: int = Field(..., gt=0)
    student_id: Optional[int] = Field(default=None, gt=0)


class StudentPayFeeSelectRequest(BaseModel):
    fee_type: str = Field(..., min_length=2, max_length=80)  # exam, college, hostel
    semester: int = Field(..., ge=1, le=12)
    amount: Optional[Decimal] = Field(default=None, gt=0)


class CreateOrderResponse(BaseModel):
    payment_id: int
    mode: str  # "razorpay" or "demo"
    key_id: Optional[str] = None
    order_id: str
    amount: Decimal
    amount_paise: int
    currency: str
    college_name: str
    college_code: str
    college_upi_id: str
    bank_name: Optional[str] = None
    bank_account_name: Optional[str] = None
    bank_account_number: Optional[str] = None
    bank_ifsc: Optional[str] = None
    upi_uri: str
    qr_image_data_url: str
    fee_title: str
    student_name: str
    roll_number: str
    student_email: str
    student_phone: Optional[str] = None


class VerifyPaymentRequest(BaseModel):
    payment_id: int = Field(..., gt=0)
    gateway_order_id: str = Field(..., min_length=3, max_length=120)
    gateway_payment_id: Optional[str] = Field(default=None, max_length=120)
    gateway_signature: Optional[str] = Field(default=None, max_length=255)
    payment_method: Optional[str] = Field(default="razorpay", max_length=50)


class PaymentOut(ORMBaseModel):
    id: int
    college_id: int
    student_id: int
    fee_id: int
    amount: Decimal
    currency: str
    payment_method: Optional[str]
    gateway_order_id: Optional[str]
    gateway_payment_id: Optional[str]
    status: str
    paid_at: Optional[datetime] = None
    created_at: datetime


class ReceiptOut(ORMBaseModel):
    id: int
    college_id: int
    student_id: int
    payment_id: int
    receipt_number: str
    amount_paid: Decimal
    pdf_path: Optional[str]
    email_sent: bool
    email_sent_at: Optional[datetime] = None
    issued_at: datetime


class ReceiptDetailOut(ReceiptOut):
    college_name: str
    college_code: str
    student_name: str
    roll_number: str
    student_email: str
    fee_title: str
    fee_category: str
    payment_method: Optional[str] = None
    gateway_payment_id: Optional[str] = None


class VerifyPaymentResponse(BaseModel):
    message: str
    email_status: str
    payment: PaymentOut
    receipt: ReceiptDetailOut


# --- Dashboard Stats Schemas ---
class SuperAdminStats(BaseModel):
    total_colleges: int
    active_colleges: int
    total_college_admins: int
    total_students: int
    total_fees_count: int
    total_payments_success: int
    total_revenue: Decimal


class CollegeAdminStats(BaseModel):
    college_id: int
    college_name: str
    college_code: str
    total_students: int
    pending_fees_count: int
    pending_fees_amount: Decimal
    paid_fees_count: int
    total_collected: Decimal


# --- Public Fee Session & QR Payment Schemas ---
class PublicCollegesResponse(BaseModel):
    colleges: List[PublicCollegeOut]
    sessions: List[str]


class PublicStudentOut(ORMBaseModel):
    id: int
    college_id: int
    roll_number: str
    full_name: str
    email: str
    department: str
    semester: int
    academic_year: str


class PublicFeeLookupOut(BaseModel):
    college: PublicCollegeOut
    student: PublicStudentOut
    academic_year: Optional[str] = None
    fees: List[FeeOut]
    receipts: List[ReceiptDetailOut]


class PublicCreateQrOrderRequest(BaseModel):
    college_id: int = Field(..., gt=0)
    roll_number: str = Field(..., min_length=1, max_length=50)
    fee_id: int = Field(..., gt=0)

    @_apply_validator("roll_number")
    def normalize_roll(cls, value: str) -> str:
        return value.strip().upper()


class PublicQrOrderResponse(BaseModel):
    payment_id: int
    mode: str  # "razorpay" or "demo"
    key_id: Optional[str] = None
    order_id: str
    amount: Decimal
    amount_paise: int
    currency: str
    upi_uri: str
    qr_image_data_url: str
    college: PublicCollegeOut
    student_name: str
    roll_number: str
    student_email: str
    fee_title: str


class PublicVerifyPaymentRequest(BaseModel):
    college_id: int = Field(..., gt=0)
    roll_number: str = Field(..., min_length=1, max_length=50)
    payment_id: int = Field(..., gt=0)
    gateway_order_id: str = Field(..., min_length=3, max_length=120)
    gateway_payment_id: Optional[str] = Field(default=None, max_length=120)
    gateway_signature: Optional[str] = Field(default=None, max_length=255)
    payment_method: Optional[str] = Field(default="upi_qr", max_length=50)

    @_apply_validator("roll_number")
    def normalize_roll(cls, value: str) -> str:
        return value.strip().upper()
