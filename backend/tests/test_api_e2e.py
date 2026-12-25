"""End-to-end API tests for multi-college auth, isolation, fees, payments, and PDF receipts."""

import sys
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from database import Base, get_db  # noqa: E402
from main import app  # noqa: E402
import models  # noqa: E402, F401


def _build_test_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def test_full_multi_college_fee_and_receipt_flow():
    client = _build_test_client()
    created_pdfs = []

    try:
        # 1. Setup status before Super Admin exists
        res = client.get("/api/v1/auth/setup-status")
        assert res.status_code == 200
        assert res.json()["has_super_admin"] is False

        # 2. Bootstrap Super Admin (works once, locked afterwards)
        boot = client.post(
            "/api/v1/auth/bootstrap-super-admin",
            json={
                "full_name": "Root Admin",
                "email": "root@platform.test",
                "password": "StrongPassword123",
            },
        )
        assert boot.status_code == 201
        super_token = boot.json()["access_token"]
        super_headers = {"Authorization": f"Bearer {super_token}"}

        second_boot = client.post(
            "/api/v1/auth/bootstrap-super-admin",
            json={
                "full_name": "Attacker",
                "email": "hacker@platform.test",
                "password": "Password123",
            },
        )
        assert second_boot.status_code == 403

        # 3. Super Admin creates two colleges (with Bank & UPI details on College 1)
        c1 = client.post(
            "/api/v1/colleges",
            headers=super_headers,
            json={
                "name": "Alpha Engineering College",
                "code": "AEC",
                "email": "accounts@aec.test",
                "phone": "1112223334",
                "address": "Alpha Campus",
                "upi_id": "aecfees@okaxis",
                "bank_name": "State Bank of India",
                "bank_account_name": "Alpha Engineering Fee Account",
                "bank_account_number": "30458912345",
                "bank_ifsc": "SBIN0001234",
            },
        )
        assert c1.status_code == 201
        college_1_id = c1.json()["id"]

        c2 = client.post(
            "/api/v1/colleges",
            headers=super_headers,
            json={
                "name": "Beta Science College",
                "code": "BSC",
                "email": "accounts@bsc.test",
            },
        )
        assert c2.status_code == 201
        college_2_id = c2.json()["id"]

        # 4. Super Admin creates College Admin for College 1
        admin_res = client.post(
            "/api/v1/auth/college-admins",
            headers=super_headers,
            json={
                "college_id": college_1_id,
                "full_name": "AEC Admin",
                "email": "admin@aec.test",
                "password": "AdminPassword123",
            },
        )
        assert admin_res.status_code == 201

        admin_login = client.post(
            "/api/v1/auth/login",
            json={"email": "admin@aec.test", "password": "AdminPassword123"},
        )
        assert admin_login.status_code == 200
        admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

        # Multi-college isolation: AEC Admin cannot access BSC students
        cross_college = client.get(
            f"/api/v1/colleges/{college_2_id}/students",
            headers=admin_headers,
        )
        assert cross_college.status_code == 403

        # 5. AEC Admin adds a student with login account & assigns a fee
        stu_res = client.post(
            f"/api/v1/colleges/{college_1_id}/students",
            headers=admin_headers,
            json={
                "roll_number": "AEC001",
                "full_name": "Student One",
                "email": "student1@aec.test",
                "department": "CSE",
                "semester": 2,
                "academic_year": "2026-2027",
                "password": "StudentPassword123",
            },
        )
        assert stu_res.status_code == 201
        student_id = stu_res.json()["id"]

        fee_res = client.post(
            f"/api/v1/colleges/{college_1_id}/fees",
            headers=admin_headers,
            json={
                "student_id": student_id,
                "title": "Tuition Fee Sem 2",
                "category": "tuition",
                "amount": "15000.00",
                "due_date": "2027-01-15",
                "academic_year": "2026-2027",
            },
        )
        assert fee_res.status_code == 201
        fee_id = fee_res.json()["id"]

        # 6. Student logs in, pays via demo/razorpay order + verify, downloads ReportLab PDF
        stu_login = client.post(
            "/api/v1/auth/login",
            json={"email": "student1@aec.test", "password": "StudentPassword123"},
        )
        assert stu_login.status_code == 200
        stu_headers = {"Authorization": f"Bearer {stu_login.json()['access_token']}"}

        order_res = client.post(
            f"/api/v1/colleges/{college_1_id}/payments/create-order",
            headers=stu_headers,
            json={"fee_id": fee_id},
        )
        assert order_res.status_code == 201
        order = order_res.json()
        assert order["amount_paise"] == 1500000

        verify_res = client.post(
            f"/api/v1/colleges/{college_1_id}/payments/verify",
            headers=stu_headers,
            json={
                "payment_id": order["payment_id"],
                "gateway_order_id": order["order_id"],
                "payment_method": "upi",
            },
        )
        assert verify_res.status_code == 200
        receipt = verify_res.json()["receipt"]
        assert receipt["receipt_number"].startswith("RCPT-AEC-")

        pdf_res = client.get(
            f"/api/v1/colleges/{college_1_id}/receipts/{receipt['id']}/download",
            headers=stu_headers,
        )
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.content[:4] == b"%PDF"

        pdf_file = Path(__file__).resolve().parents[1] / "receipts" / f"{receipt['receipt_number']}.pdf"
        if pdf_file.exists():
            created_pdfs.append(pdf_file)

        # Verify fee status changed to paid
        my_fees = client.get(f"/api/v1/colleges/{college_1_id}/fees", headers=stu_headers)
        assert my_fees.status_code == 200
        assert my_fees.json()[0]["status"] == "paid"

        # 7. Test Public Fee Website flow: lookup by Register Number -> QR code -> Verify -> PDF download
        fee2 = client.post(
            f"/api/v1/colleges/{college_1_id}/fees",
            headers=admin_headers,
            json={
                "student_id": student_id,
                "title": "Exam Fee Sem 2",
                "category": "exam",
                "amount": "2500.00",
                "due_date": "2027-02-01",
                "academic_year": "2026-2027",
            },
        )
        assert fee2.status_code == 201
        fee2_id = fee2.json()["id"]

        pub_colleges = client.get("/api/v1/public/colleges")
        assert pub_colleges.status_code == 200
        assert pub_colleges.json()["colleges"][0]["upi_id"] == "aecfees@okaxis"

        lookup = client.get(
            f"/api/v1/public/lookup?college_id={college_1_id}&roll_number=AEC001&academic_year=2026-2027"
        )
        assert lookup.status_code == 200
        assert lookup.json()["student"]["roll_number"] == "AEC001"

        qr_order = client.post(
            "/api/v1/public/create-qr-order",
            json={
                "college_id": college_1_id,
                "roll_number": "AEC001",
                "fee_id": fee2_id,
            },
        )
        assert qr_order.status_code == 201
        qr_data = qr_order.json()
        assert qr_data["qr_image_data_url"].startswith("data:image/png;base64,")
        assert "pa=aecfees%40okaxis" in qr_data["upi_uri"]
        assert qr_data["college"]["bank_ifsc"] == "SBIN0001234"

        pub_verify = client.post(
            "/api/v1/public/verify-payment",
            json={
                "college_id": college_1_id,
                "roll_number": "AEC001",
                "payment_id": qr_data["payment_id"],
                "gateway_order_id": qr_data["order_id"],
                "gateway_payment_id": "UTR9876543210",
                "payment_method": "upi_qr",
            },
        )
        assert pub_verify.status_code == 200
        pub_receipt = pub_verify.json()["receipt"]

        pub_pdf = client.get(
            f"/api/v1/public/receipts/{pub_receipt['id']}/download?college_id={college_1_id}&roll_number=AEC001"
        )
        assert pub_pdf.status_code == 200
        assert pub_pdf.content[:4] == b"%PDF"

        pub_pdf_file = Path(__file__).resolve().parents[1] / "receipts" / f"{pub_receipt['receipt_number']}.pdf"
        if pub_pdf_file.exists():
            created_pdfs.append(pub_pdf_file)

        # 8. Test Student Portal "Pay Fee" -> Fee Type + Semester -> Payment Methods flow
        sel_order = client.post(
            f"/api/v1/colleges/{college_1_id}/payments/initiate-student-fee",
            headers=stu_headers,
            json={
                "fee_type": "hostel_fee",
                "semester": 2,
                "amount": "12000.00",
            },
        )
        assert sel_order.status_code == 201
        sel_data = sel_order.json()
        assert sel_data["fee_title"] == "Hostel Fee - Semester 2"
        assert sel_data["qr_image_data_url"].startswith("data:image/png;base64,")

        sel_verify = client.post(
            f"/api/v1/colleges/{college_1_id}/payments/verify",
            headers=stu_headers,
            json={
                "payment_id": sel_data["payment_id"],
                "gateway_order_id": sel_data["order_id"],
                "gateway_payment_id": "DC_XXXX_4242",
                "payment_method": "debit_card",
            },
        )
        assert sel_verify.status_code == 200
        sel_receipt = sel_verify.json()["receipt"]
        sel_pdf_file = Path(__file__).resolve().parents[1] / "receipts" / f"{sel_receipt['receipt_number']}.pdf"
        if sel_pdf_file.exists():
            created_pdfs.append(sel_pdf_file)
    finally:
        app.dependency_overrides.clear()
        for pdf_file in created_pdfs:
            if pdf_file.exists():
                pdf_file.unlink()
