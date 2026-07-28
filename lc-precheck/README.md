# LC Pre-Check

Self-serve LC document pre-check tool for exporters, trading companies, and freight forwarders.

**Advisory only** — catches mechanical discrepancies (dates, amounts, quantities, ports, missing documents) before bank submission. Not a compliance certification.

## Stack

| Layer | Tech |
|---|---|
| Frontend | Next.js 14, TypeScript, TailwindCSS |
| Backend | FastAPI, SQLAlchemy, Pydantic |
| Database | PostgreSQL |
| Extraction | Claude Vision + Tesseract fallback |
| Validation | Pure Python rule engine (no LLM) |
| Auth | Supabase Auth (dev-token bypass for local) |

## Quick Start

### Option 1: Docker Compose

```bash
cd lc-precheck/docker
cp ../backend/.env.example ../backend/.env
# Optional: set ANTHROPIC_API_KEY in .env
docker compose up --build
```

- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API docs: http://localhost:8000/docs

### Option 2: Local Development

**Backend:**

```bash
cd lc-precheck/backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Start PostgreSQL locally, then:
uvicorn main:app --reload --port 8000
```

**Frontend:**

```bash
cd lc-precheck/frontend
npm install
cp .env.local.example .env.local
npm run dev
```

### Dev Auth

With `DEBUG=true`, the frontend uses `dev-token` when Supabase is not configured. Sign up/login will work against the backend without Supabase.

## User Flow

1. Sign up → Dashboard
2. New Transaction → Upload LC PDF
3. Review extracted LC fields (correct if needed)
4. Upload supporting documents (invoice, packing list, B/L, insurance)
5. Review document fields
6. Run compliance check → View report → Export PDF

## Project Structure

```
lc-precheck/
├── frontend/          # Next.js app
├── backend/           # FastAPI app
├── ai/                # Prompts, schemas, eval cases
├── docker/            # Docker Compose + Dockerfiles
└── docs/              # API contract
```

## Key Files

- `backend/app/services/rule_engine.py` — deterministic validation (unit tested)
- `backend/app/services/extraction_service.py` — Claude/Tesseract extraction
- `ai/prompts/` — versioned extraction prompts per document type
- `ai/eval/sample_cases.yaml` — regression test cases

## Running Tests

```bash
cd lc-precheck/backend
pip install pytest pytest-asyncio
PYTHONPATH=. pytest tests/ -v
```

## SWIFT LC Example

The extraction service includes a SWIFT MT700 text parser. Test with the sample in `ai/eval/sample_lc_swift.txt` — upload as a `.txt` or `.pdf` containing the SWIFT message text.

Expected extraction from the sample LC:
- Reference: ILC00021891HOTR
- Amount: USD 70,100
- Latest shipment: 2025 Oct 31
- Ports: Shanghai → Jebel Ali

## Environment Variables

See `backend/.env.example` and `frontend/.env.local.example`.

Required for production extraction: `ANTHROPIC_API_KEY`

Required for production auth: Supabase credentials

## Roadmap

See `../lc-automation-mvp-roadmap.md` for the full MVP plan.

Phase 1–5 implemented in this scaffold. Phase 6+ (billing, teams, expanded rules) not yet built.

## Disclaimer

This tool provides advisory pre-check results only. It does not guarantee bank acceptance of documents. Users must verify all extracted data and review results before submission.
