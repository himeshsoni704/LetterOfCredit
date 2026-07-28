# LetterOfCredit (LC Pre-Check MVP)

An AI-powered & deterministic compliance pre-check web application for international trade Letters of Credit (LC MT700) and supporting shipping documents.

## Features
- **SWIFT MT700 Parser**: Deterministic regex-based extraction of key LC fields (amounts, issue/expiry dates, latest shipment date, ports, applicant, beneficiary, amount tolerance, required documents).
- **Deterministic Rule Engine**: Pure Python cross-validation checks for amounts, shipment dates, port matching, document presence, and weight/quantity consistency without LLM hallucinations.
- **Modern Next.js 14 Frontend**: Interactive dashboard, single-click "Load Example MT700 LC" feature, raw text paste support, document review UI, and compliance report export.
- **Zero-Dependency Local Setup**: Default SQLite fallback (`sqlite+aiosqlite`) allowing local execution without PostgreSQL setup.

## Project Structure
```text
.
├── lc-automation-mvp-roadmap.md   # Architectural specification & roadmap
├── lc-precheck/
│   ├── backend/                  # FastAPI Python backend
│   │   ├── app/
│   │   │   ├── api/              # REST Endpoints
│   │   │   ├── core/             # Database & Config
│   │   │   ├── services/         # Extraction Service & Deterministic Rule Engine
│   │   │   └── workers/          # Background extraction task handler
│   │   └── tests/                # Pytest unit tests for rule engine & SWIFT parser
│   └── frontend/                 # Next.js 14 + Tailwind CSS Web Frontend
│       └── app/                  # App Router pages (Dashboard, Upload, Review, Report)
└── README.md
```

## Quick Start

### 1. Backend Setup (FastAPI)
```bash
cd lc-precheck/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
- API Documentation: `http://localhost:8000/docs`

### 2. Frontend Setup (Next.js)
```bash
cd lc-precheck/frontend
npm install
npm run dev
```
- Web Application: `http://localhost:3000`

### 3. Run Tests
```bash
cd lc-precheck/backend
source .venv/bin/activate
PYTHONPATH=. pytest tests/ -v
```

## License
MIT
