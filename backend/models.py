"""SQLAlchemy ORM models for the Multi-College Smart Fee Payment System."""

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import relationship

from database import Base


class College(Base):
    """Represents a registered college tenant in the multi-college platform."""

    __tablename__ = "colleges"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    code = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(255), nullable=False)
    phone = Column(String(30), nullable=True)
    address = Column(Text, nullable=True)
    upi_id = Column(String(120), nullable=True)
    bank_name = Column(String(150), nullable=True)
    bank_account_name = Column(String(150), nullable=True)
    bank_account_number = Column(String(50), nullable=True)
    bank_ifsc = Column(String(20), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)

    # Relationships
    users = relationship("User", back_populates="college", cascade="all, delete-orphan")
    students = relationship("Student", back_populates="college", cascade="all, delete-orphan")
    fees = relationship("Fee", back_populates="college", cascade="all, delete-orphan")
    payments = relationship("Payment", back_populates="college", cascade="all, delete-orphan")
    receipts = relationship("Receipt", back_populates="college", cascade="all, delete-orphan")


class User(Base):
    """User account supporting Super Admin, College Admin, and Student roles."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    # Nullable for super_admin; required at business layer for college_admin and student
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=True, index=True)
    full_name = Column(String(150), nullable=False)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(30), nullable=False, index=True)  # super_admin, college_admin, student
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)

    college = relationship("College", back_populates="users")
    student_profile = relationship("Student", back_populates="user", uselist=False)


class Student(Base):
    """Student profile scoped to a specific college via college_id."""

    __tablename__ = "students"
    __table_args__ = (
        UniqueConstraint("college_id", "roll_number", name="uq_students_college_roll"),
        UniqueConstraint("college_id", "email", name="uq_students_college_email"),
    )

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, unique=True)
    roll_number = Column(String(50), nullable=False)
    full_name = Column(String(150), nullable=False)
    email = Column(String(255), nullable=False, index=True)
    phone = Column(String(30), nullable=True)
    department = Column(String(100), nullable=False)
    semester = Column(Integer, nullable=False)
    academic_year = Column(String(20), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)

    college = relationship("College", back_populates="students")
    user = relationship("User", back_populates="student_profile")
    fees = relationship("Fee", back_populates="student", cascade="all, delete-orphan")
    payments = relationship("Payment", back_populates="student", cascade="all, delete-orphan")
    receipts = relationship("Receipt", back_populates="student", cascade="all, delete-orphan")


class Fee(Base):
    """Fee record assigned under a college (and optionally linked to a student)."""

    __tablename__ = "fees"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=True, index=True)
    title = Column(String(150), nullable=False)
    category = Column(String(80), nullable=False)  # tuition, hostel, exam, library, etc.
    amount = Column(Numeric(10, 2), nullable=False)
    due_date = Column(Date, nullable=False)
    academic_year = Column(String(20), nullable=False)
    status = Column(String(30), default="pending", nullable=False, index=True)  # pending, paid, overdue, cancelled
    description = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)

    college = relationship("College", back_populates="fees")
    student = relationship("Student", back_populates="fees")
    payments = relationship("Payment", back_populates="fee", cascade="all, delete-orphan")


class Payment(Base):
    """Payment transaction record scoped by college_id (gateway integration comes later)."""

    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    fee_id = Column(Integer, ForeignKey("fees.id", ondelete="CASCADE"), nullable=False, index=True)
    amount = Column(Numeric(10, 2), nullable=False)
    currency = Column(String(10), default="INR", nullable=False)
    payment_method = Column(String(50), nullable=True)
    gateway_order_id = Column(String(120), unique=True, nullable=True, index=True)
    gateway_payment_id = Column(String(120), unique=True, nullable=True, index=True)
    gateway_signature = Column(String(255), nullable=True)
    status = Column(String(30), default="created", nullable=False, index=True)  # created, pending, success, failed, refunded
    paid_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)

    college = relationship("College", back_populates="payments")
    student = relationship("Student", back_populates="payments")
    fee = relationship("Fee", back_populates="payments")
    receipt = relationship("Receipt", back_populates="payment", uselist=False, cascade="all, delete-orphan")


class Receipt(Base):
    """Generated e-receipt metadata for a completed payment."""

    __tablename__ = "receipts"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    payment_id = Column(Integer, ForeignKey("payments.id", ondelete="CASCADE"), unique=True, nullable=False)
    receipt_number = Column(String(80), unique=True, nullable=False, index=True)
    amount_paid = Column(Numeric(10, 2), nullable=False)
    pdf_path = Column(String(500), nullable=True)
    email_sent = Column(Boolean, default=False, nullable=False)
    email_sent_at = Column(DateTime(timezone=True), nullable=True)
    issued_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    college = relationship("College", back_populates="receipts")
    student = relationship("Student", back_populates="receipts")
    payment = relationship("Payment", back_populates="receipt")
