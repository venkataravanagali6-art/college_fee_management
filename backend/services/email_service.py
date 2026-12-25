"""SMTP automated email delivery service for e-receipts."""

import os
import smtplib
from email.message import EmailMessage
from pathlib import Path
from typing import Tuple

from database import parse_bool

PLACEHOLDER_EMAILS = {"", "your_email@example.com"}
PLACEHOLDER_PASSWORDS = {"", "your_smtp_app_password_here"}


def is_smtp_configured() -> bool:
    """Return True when real SMTP credentials are configured in .env."""
    host = os.getenv("SMTP_HOST", "").strip()
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").strip()
    from_email = os.getenv("SMTP_FROM_EMAIL", "").strip()
    return (
        bool(host)
        and user not in PLACEHOLDER_EMAILS
        and password not in PLACEHOLDER_PASSWORDS
        and from_email not in PLACEHOLDER_EMAILS
    )


def send_receipt_email(
    *,
    to_email: str,
    student_name: str,
    college_name: str,
    receipt_number: str,
    fee_title: str,
    amount_paid: str,
    currency: str,
    pdf_path: Path,
) -> Tuple[bool, str]:
    """Send the generated PDF e-receipt to the student via SMTP."""
    if not is_smtp_configured():
        return (
            False,
            "SMTP credentials are not configured in .env; PDF receipt saved locally.",
        )

    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_password = os.getenv("SMTP_PASSWORD", "").strip()
    from_email = os.getenv("SMTP_FROM_EMAIL", smtp_user).strip()
    from_name = os.getenv("SMTP_FROM_NAME", "College Fee E-Receipt System").strip()
    use_tls = parse_bool(os.getenv("SMTP_USE_TLS", "true"), default=True)

    message = EmailMessage()
    message["Subject"] = f"Fee Payment E-Receipt ({receipt_number}) - {college_name}"
    message["From"] = f"{from_name} <{from_email}>"
    message["To"] = to_email

    plain_body = (
        f"Dear {student_name},\n\n"
        f"Your fee payment to {college_name} has been confirmed.\n\n"
        f"Receipt Number: {receipt_number}\n"
        f"Fee Item: {fee_title}\n"
        f"Amount Paid: {currency} {amount_paid}\n\n"
        f"Your official PDF e-receipt is attached to this email.\n\n"
        f"Regards,\n{college_name}"
    )
    html_body = f"""
    <html>
      <body style="font-family: Arial, sans-serif; color: #1f2937;">
        <h2 style="color: #1d4ed8;">Fee Payment Confirmation</h2>
        <p>Dear <strong>{student_name}</strong>,</p>
        <p>Your fee payment to <strong>{college_name}</strong> has been received.</p>
        <table style="border-collapse: collapse; margin: 12px 0;">
          <tr><td style="padding: 4px 12px 4px 0;"><strong>Receipt Number:</strong></td><td>{receipt_number}</td></tr>
          <tr><td style="padding: 4px 12px 4px 0;"><strong>Fee Item:</strong></td><td>{fee_title}</td></tr>
          <tr><td style="padding: 4px 12px 4px 0;"><strong>Amount Paid:</strong></td><td>{currency} {amount_paid}</td></tr>
        </table>
        <p>Please find your official PDF e-receipt attached.</p>
      </body>
    </html>
    """
    message.set_content(plain_body)
    message.add_alternative(html_body, subtype="html")

    if pdf_path.exists():
        pdf_bytes = pdf_path.read_bytes()
        message.add_attachment(
            pdf_bytes,
            maintype="application",
            subtype="pdf",
            filename=pdf_path.name,
        )

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
            if use_tls:
                server.starttls()
            server.login(smtp_user, smtp_password)
            server.send_message(message)
        return True, f"E-receipt email sent to {to_email}."
    except Exception as exc:
        return False, f"SMTP email delivery failed: {exc}"
