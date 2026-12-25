# Multi-College Smart Fee Payment and Automated E-Receipt Generation System

A web application that allows multiple colleges to manage student fees, collect online payments using **Razorpay**, generate official PDF e-receipts using **ReportLab**, and send automated confirmation emails via **SMTP**.

---

## Tech Stack

- **Frontend:** HTML, CSS, JavaScript (separate `frontend/` folder)
- **Backend:** Python FastAPI (separate `backend/` folder)
- **Database:** MySQL (SQLAlchemy + PyMySQL)
- **Payment Gateway:** Razorpay
- **PDF Generation:** ReportLab
- **Email Delivery:** SMTP

---

## User Roles

1. **Student** – Views assigned fees, pays fees online via Razorpay, downloads PDF e-receipts, and receives email receipts.
2. **College Admin** – Manages their own college's students, fee structures, and fee payment records.
3. **Super Admin** – Onboards and manages multiple colleges, college admins, and platform-wide settings.

---

## Project Folder Structure

```text
college_fee/
├── .env.example                 # Template for environment variables (no real secrets)
├── .gitignore                   # Files ignored by Git (.env, venv, __pycache__, PDFs)
├── README.md                    # Project overview and setup instructions
├── requirements.txt             # Python dependencies
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI application entry point
│   │   ├── core/
│   │   │   ├── config.py        # Loads settings from .env
│   │   │   └── security.py      # Password hashing & JWT helpers (Phase 2)
│   │   ├── db/
│   │   │   ├── base.py          # SQLAlchemy declarative Base
│   │   │   └── session.py       # MySQL engine, SessionLocal, get_db()
│   │   ├── models/              # MySQL database tables (Phase 2)
│   │   ├── schemas/             # Pydantic request/response schemas (Phase 2+)
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── router.py    # Central API v1 router
│   │   │       └── endpoints/
│   │   │           └── health.py # Server & MySQL health check endpoints
│   │   └── services/            # Auth, Razorpay, ReportLab PDF, SMTP services
│   ├── receipts/                # Generated PDF receipts (gitignored)
│   └── tests/                   # Backend tests
└── frontend/
    ├── index.html               # Landing page & backend health check
    ├── css/
    │   └── styles.css           # Stylesheet
    ├── js/
    │   └── app.js               # Frontend JavaScript entry point
    ├── assets/                  # Static images/icons
    └── pages/
        ├── student/             # Student portal pages
        ├── college_admin/       # College Admin portal pages
        └── super_admin/         # Super Admin portal pages
```

---

## Prerequisites

- **Python 3.10 or higher** recommended (Python 3.7+ is also supported via version markers in `requirements.txt`)
- **MySQL** (installed locally or accessible over the network)

---

## Phase 1 Setup Instructions

### 1. Create and Activate a Python Virtual Environment

From the project root (`college_fee/`):

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 2. Install Dependencies

```powershell
pip install -r requirements.txt
```

### 3. Configure Environment Variables

1. Copy `.env.example` to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Open `.env` and update your MySQL username, password, database name, `JWT_SECRET_KEY`, Razorpay keys, and SMTP details.

### 4. Create the MySQL Database

Open MySQL (`mysql` CLI or MySQL Workbench) and create the database matching `MYSQL_DB` in your `.env`:

```sql
CREATE DATABASE college_fee_db;
```

### 5. Run the FastAPI Backend

From the `backend/` folder:

```powershell
cd backend
uvicorn main:app --reload
```

Or from the root folder (`college_fee/`):

```powershell
uvicorn main:app --app-dir backend --reload
```

Once running, open:
- API Docs (Swagger UI): http://127.0.0.1:8000/docs
- Health Check: http://127.0.0.1:8000/health
- Database Check: http://127.0.0.1:8000/health/db

### 6. Open the Frontend

Open `frontend/index.html` using a local static server (for example, VS Code Live Server or `python -m http.server 5500 --directory frontend`) and visit `http://127.0.0.1:5500`.

---

## Development Roadmap

- **Phase 1 (Completed):** Project folder structure, dependency setup, `.env.example`, `.gitignore`, `README.md`, initial FastAPI app, and MySQL configuration.
- **Phase 2 (Completed):** SQLAlchemy ORM models (`colleges`, `users`, `students`, `fees`, `payments`, `receipts`), Pydantic schemas, services, and API routers.
- **Phase 3:** Secure authentication & role-based access control (`Student`, `College Admin`, `Super Admin`).
- **Phase 4:** College, student, and fee management APIs + frontend dashboards.
- **Phase 5:** Razorpay payment integration, ReportLab PDF e-receipt generation, and SMTP automated email delivery.
