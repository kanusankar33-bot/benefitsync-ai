# BenefitSync AI

**Tagline:** *Catch Benefits Data Errors Before They Become Expensive Problems.*

BenefitSync AI is a multi-tenant, subscription-based SaaS platform for independent employee benefits agencies, insurance brokers, and third-party administrators (TPAs). It automates employee benefits data validation and cross-file reconciliation alongside existing ben-admin platforms (Employee Navigator, Ease, Selerix, bswift) and serves as a central data integration layer connecting SFTP, payroll, HRIS, carriers, and enrollment systems.

## Architecture
- **Frontend:** Next.js 15, React, TypeScript, Tailwind CSS, Recharts, Lucide Icons
- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2.x, Alembic, pandas, openpyxl, fpdf2, paramiko, Stripe SDK
- **Database:** PostgreSQL 16 (normalized multi-tenant schema with UUID primary keys)
- **Security:** bcrypt password hashing, JWT access/refresh tokens, TOTP MFA, Fernet field encryption (Tax IDs, SFTP credentials, MFA secrets), RBAC (6 roles), sliding-window rate limiting, PII-safe audit logs, untrusted upload sanitization

## Quick Start (Local / Docker)

### 1. Start PostgreSQL
```bash
docker compose up -d postgres
```

### 2. Backend Setup & Seed
```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/alembic upgrade head
PYTHONPATH=. .venv/bin/python app/seed.py
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

### Synthetic Demo Credentials
- **Super Admin + Agency Plus (`Meridian Benefits Partners`):** `admin@benefitsync.ai` / `AdminPass123!`
- **Isolated Tenant (`Summit Group Advisors`, Professional):** `sarah@summitadvisors.example` / `AgencyPass123!`

## Running Automated Tests
```bash
cd backend
PYTHONPATH=. .venv/bin/pytest -v
```

## Documentation
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [Security & Compliance Checklist](docs/SECURITY_CHECKLIST.md)
- [Monthly Operating Cost Report ($50 Budget)](docs/COST_REPORT.md)
