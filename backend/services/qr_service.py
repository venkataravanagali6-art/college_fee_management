"""QR code generation service for UPI and fee payment checkout."""

import base64
from io import BytesIO
from urllib.parse import quote

import qrcode


def build_upi_payment_uri(
    *,
    upi_id: str,
    payee_name: str,
    transaction_ref: str,
    note: str,
    amount: str,
    currency: str = "INR",
) -> str:
    """Build a standard UPI intent URI scannable by UPI apps."""
    params = (
        f"pa={quote(upi_id)}"
        f"&pn={quote(payee_name)}"
        f"&tr={quote(transaction_ref)}"
        f"&tn={quote(note)}"
        f"&am={quote(amount)}"
        f"&cu={quote(currency)}"
    )
    return f"upi://pay?{params}"


def generate_qr_data_url(data: str) -> str:
    """Render a QR code PNG and return it as a base64 data URI."""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=3,
    )
    qr.add_data(data)
    qr.make(fit=True)

    img = qr.make_image(fill_color="#0f172a", back_color="#ffffff")
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"
