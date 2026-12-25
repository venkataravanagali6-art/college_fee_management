"""ReportLab PDF e-receipt generation service."""

import os
from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def get_receipts_directory() -> Path:
    """Resolve and create the PDF receipts output directory from .env (or /tmp on Vercel)."""
    if os.getenv("VERCEL"):
        raw_dir = os.getenv("RECEIPTS_DIR", "/tmp/receipts").strip()
        path = Path(raw_dir)
        if not path.is_absolute():
            path = Path("/tmp/receipts")
    else:
        raw_dir = os.getenv("RECEIPTS_DIR", "backend/receipts").strip()
        path = Path(raw_dir)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
    path.mkdir(parents=True, exist_ok=True)
    return path


def generate_receipt_pdf(
    *,
    receipt_number: str,
    issued_at: datetime,
    college_name: str,
    college_code: str,
    college_email: str,
    college_phone: str,
    college_address: str,
    student_name: str,
    roll_number: str,
    student_email: str,
    department: str,
    semester: int,
    academic_year: str,
    fee_title: str,
    fee_category: str,
    amount_paid: str,
    currency: str,
    payment_method: str,
    gateway_order_id: str,
    gateway_payment_id: str,
) -> Path:
    """Generate an official formatted PDF fee e-receipt using ReportLab."""
    receipts_dir = get_receipts_directory()
    safe_filename = f"{receipt_number}.pdf"
    pdf_path = receipts_dir / safe_filename

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CollegeTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.HexColor("#1e3a8a"),
        spaceAfter=2,
    )
    subtitle_style = ParagraphStyle(
        "CollegeSub",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#4b5563"),
        spaceAfter=6,
    )
    banner_style = ParagraphStyle(
        "ReceiptBanner",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.white,
        alignment=1,
    )
    section_style = ParagraphStyle(
        "SectionHeader",
        parent=styles["Heading3"],
        fontSize=11,
        textColor=colors.HexColor("#1e3a8a"),
        spaceBefore=8,
        spaceAfter=4,
    )
    footer_style = ParagraphStyle(
        "FooterNote",
        parent=styles["Normal"],
        fontSize=8.5,
        textColor=colors.HexColor("#6b7280"),
        alignment=1,
    )

    elements = []

    # College Header
    elements.append(Paragraph(f"{college_name} ({college_code})", title_style))
    contact_parts = [p for p in [college_address, college_email, college_phone] if p]
    if contact_parts:
        elements.append(Paragraph(" | ".join(contact_parts), subtitle_style))
    elements.append(Spacer(1, 6))

    # Official Banner
    banner = Table([[Paragraph("OFFICIAL FEE PAYMENT E-RECEIPT", banner_style)]], colWidths=[174 * mm])
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#1d4ed8")),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elements.append(banner)
    elements.append(Spacer(1, 10))

    # Receipt Metadata
    issued_str = issued_at.strftime("%Y-%m-%d %H:%M:%S")
    meta_data = [
        ["Receipt Number:", receipt_number, "Payment Status:", "PAID"],
        ["Issued Date:", issued_str, "Payment Method:", (payment_method or "razorpay").upper()],
        ["Order ID:", gateway_order_id or "-", "Transaction ID:", gateway_payment_id or "-"],
    ]
    meta_table = Table(meta_data, colWidths=[34 * mm, 53 * mm, 34 * mm, 53 * mm])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eff6ff")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#eff6ff")),
                ("TEXTCOLOR", (3, 0), (3, 0), colors.HexColor("#047857")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTNAME", (3, 0), (3, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(meta_table)
    elements.append(Spacer(1, 10))

    # Student Details
    elements.append(Paragraph("Student Details", section_style))
    student_data = [
        ["Student Name:", student_name, "Roll Number:", roll_number],
        ["Department:", department, "Semester:", str(semester)],
        ["Academic Year:", academic_year, "Email:", student_email],
    ]
    student_table = Table(student_data, colWidths=[34 * mm, 53 * mm, 34 * mm, 53 * mm])
    student_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f8fafc")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#f8fafc")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(student_table)
    elements.append(Spacer(1, 10))

    # Fee Breakdown Table
    elements.append(Paragraph("Fee Payment Summary", section_style))
    fee_data = [
        ["Fee Description", "Category", "Academic Year", f"Amount ({currency})"],
        [fee_title, fee_category.title(), academic_year, f"{amount_paid}"],
        ["", "", "Total Paid", f"{currency} {amount_paid}"],
    ]
    fee_table = Table(fee_data, colWidths=[68 * mm, 36 * mm, 35 * mm, 35 * mm])
    fee_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (2, 2), (3, 2), "Helvetica-Bold"),
                ("BACKGROUND", (2, 2), (3, 2), colors.HexColor("#ecfdf5")),
                ("TEXTCOLOR", (3, 2), (3, 2), colors.HexColor("#047857")),
                ("ALIGN", (3, 0), (3, -1), "RIGHT"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    elements.append(fee_table)
    elements.append(Spacer(1, 18))

    elements.append(
        Paragraph(
            "This is a computer-generated e-receipt issued by the Multi-College Smart Fee Payment System. "
            "No physical signature is required.",
            footer_style,
        )
    )

    doc.build(elements)
    return pdf_path
