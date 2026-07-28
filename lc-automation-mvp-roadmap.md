# LC Automation Startup — MVP Build Roadmap

**Scope decision up front:** We are building a **self-serve LC pre-check tool for exporters, trading companies, and freight forwarders** — NOT a bank-side compliance engine. Banks require SOC2/on-prem/6-18 month sales cycles a 2-person team cannot survive. Exporters/traders who currently eat discrepancy fees and delays are the fastest path to a paying pilot. Everything below is architected for that user.

---

## 1. PRODUCT DEFINITION

**MVP name (working):** LC Pre-Check

**Problem it solves:** Before an exporter submits shipping documents to their bank against an LC, they get one shot (or a costly amendment/discrepancy-fee cycle) to get it right. This tool catches the mechanical, high-frequency errors — date, amount, quantity, port, missing document — before submission, in minutes instead of a bank officer's multi-day manual review.

**First users:** SME exporters and trading companies who prepare their own documents (not banks, not large corporates with in-house trade finance departments who already have tooling). Secondary: freight forwarders preparing docs on behalf of multiple exporter clients.

**V1 essential features:**
- Create an "LC Transaction" and upload the LC PDF
- AI extraction of LC key terms (amount, currency, dates, ports, required documents, beneficiary/applicant)
- Upload supporting documents (commercial invoice, packing list, bill of lading, insurance certificate)
- AI extraction of fields from each supporting document
- **Human review/correction screen** for extracted fields (do not skip this — it's your data quality and trust mechanism)
- Deterministic rule-based cross-check: date validity, amount validity, quantity match, port match, missing-document detection
- Compliance report (pass/fail per check, severity, plain-language explanation)
- Export report as PDF
- Basic auth, company account, transaction history/dashboard

**Explicitly NOT in v1:**
- Full UCP 600 / ISBP 745 rule engine (this is Traydstream's ~10-year rule library — you're building the 20% of checks that catch 80% of real discrepancies, not full ICC coverage)
- Semantic NLP description-matching (e.g., "surgical gloves" vs "examination gloves") — high hallucination risk, defer to v2 once you have ground-truth data on real disagreements
- Bank-side integration, SWIFT MT700 parsing, core banking system connectors
- Risk/red-flag clause detection ("payment subject to buyer approval" type warnings)
- Multi-seat team roles/permissions, SSO
- On-prem/VPC deployment
- Mobile app
- Any feature requiring SOC2/ISO27001 — you don't need it until a bank asks

---

## 2. USER FLOW

```
Sign up / Login
      ↓
Dashboard (list of LC transactions, status badges)
      ↓
[+ New Transaction] → Upload LC PDF
      ↓
Processing screen (AI extracting — show progress, ~15-30s)
      ↓
LC Extraction Review screen
  — user sees extracted fields side-by-side with source doc snippet
  — user corrects any wrong field (this correction data is gold — log it)
      ↓
Upload Supporting Documents screen
  — invoice, packing list, BOL, insurance cert (multi-upload)
      ↓
Processing screen (extracting each document)
      ↓
Document Extraction Review screen (same correction pattern, per document)
      ↓
[Run Compliance Check] → Rule Engine executes
      ↓
Compliance Report screen
  — overall score, pass/fail table, severity tags, plain-language explanation per flag
      ↓
[Export PDF] / [Share] / [Mark Resolved]
      ↓
Back to Dashboard (transaction now shows compliance status)
```

**Required screens/pages:**
1. Landing page (marketing)
2. Sign up / Login
3. Dashboard (transaction list, status, quick stats)
4. New Transaction — Upload LC
5. Processing/loading state (reusable component)
6. LC Extraction Review & Correction
7. Upload Supporting Documents
8. Document Extraction Review & Correction (per document)
9. Compliance Report (view)
10. Report PDF export view
11. Company/account settings
12. Billing/subscription page (Phase 6+)

---

## 3. SYSTEM ARCHITECTURE

```
┌─────────────┐     ┌──────────────┐     ┌───────────────┐
│  Next.js FE │────▶│ FastAPI       │────▶│ PostgreSQL    │
│  (Vercel)   │◀────│ (Railway/ECS) │◀────│ (Supabase/RDS)│
└─────────────┘     └──────┬────────┘     └───────────────┘
                            │
                     ┌──────▼────────┐
                     │  Job Queue      │  (Celery + Redis, or AWS SQS)
                     └──────┬────────┘
                            │
              ┌─────────────┼─────────────┐
              ▼                           ▼
     ┌─────────────────┐         ┌──────────────────┐
     │ Extraction Worker│         │ Rule Engine        │
     │ (Claude Vision +  │        │ (pure Python,      │
     │  Tesseract fallback)│      │  no LLM)           │
     └─────────────────┘         └──────────────────┘
              │                           │
              ▼                           ▼
     ┌─────────────────┐         ┌──────────────────┐
     │ S3-compatible    │         │ PDF Report Gen     │
     │ storage (docs)   │         │ (WeasyPrint)       │
     └─────────────────┘         └──────────────────┘
```

**Frontend: Next.js 14 (App Router) + TypeScript + TailwindCSS**
Why: fastest path to a production-quality UI for a 2-person team; SSR helps the marketing/landing page; huge component ecosystem; deploys trivially to Vercel with zero infra work.

**Backend: Python FastAPI**
Why: async-native (matters when calling slow LLM/OCR APIs), typed via Pydantic (important — you want schema-validated financial data, not loose JSON), and Python has the best ecosystem for document processing (PyMuPDF, pdfplumber, pytesseract) and AI SDKs. Don't use Node here — you'll fight the ecosystem on every OCR/PDF task.

**Database: PostgreSQL (via Supabase to start)**
Why: this data is inherently relational (transaction → documents → fields → validation results) and needs referential integrity plus an audit trail — not a NoSQL fit. Supabase bundles Postgres + Auth + Storage, which removes 2-3 separate infra decisions for a 2-person team. Migrate to raw AWS RDS + S3 when you outgrow it or need enterprise compliance controls.

**AI/ML components:**
- **Claude (Sonnet, vision-capable)** via Anthropic API — primary extraction engine for LC clauses and scanned/complex documents. Structured JSON output via forced schema (tool-calling), not free-text parsing.
- **Tesseract OCR (open source)** — cheap first pass for clean, typed documents to cut API cost; escalate to Claude vision only when Tesseract confidence is low or the doc is scanned/stamped.
- **Deterministic Python rule engine** — the actual compliance logic (dates, amounts, quantities, ports, missing docs) lives in code, not in a prompt.

**Authentication: Supabase Auth (or Clerk)**
Why: don't build auth yourself. You need email/password + company-scoped accounts fast — this is a solved problem, buy it.

**Cloud deployment (MVP stage):**
- Frontend → Vercel
- Backend → Railway or Render (simplest container deploy, scale-to-zero pricing)
- DB/Storage/Auth → Supabase
- Move to AWS (ECS Fargate, RDS, S3, Cognito) only once you have a real enterprise/bank prospect requiring VPC isolation or specific data residency — don't pre-build this.

**APIs required:**
- Anthropic API (extraction + reasoning)
- Stripe (billing, Phase 6+)
- Resend or Postmark (transactional email)
- Supabase Storage / S3 (document storage)

---

## 4. AI IMPLEMENTATION

**Where AI is used vs. where it is explicitly NOT used — this distinction is the single most important architectural decision in this product.**

| Task | AI or Code? | Why |
|---|---|---|
| Reading LC PDF and pulling out amount, dates, ports, required docs | AI (LLM vision) | Free-text, variable layout — LLMs are genuinely good at this |
| Reading invoice/packing list/BOL and extracting fields | AI (LLM vision), Tesseract fallback for clean docs | Same reasoning, cost-optimized |
| Comparing shipment date to latest shipment date | **Code** | Arithmetic/date comparison — never delegate this to an LLM |
| Comparing invoice amount to LC amount | **Code** | Same — exact numeric comparison |
| Comparing quantities | **Code** | Same |
| Comparing port names | **Code** (exact match) + AI (fuzzy match flag) later | Start with exact string match; add fuzzy matching in v2 |
| Missing document detection | **Code** | Simple set comparison against LC's required-document list |
| Goods description semantic matching | AI (v2, not v1) | Genuinely needs semantic judgment, but is your highest hallucination-risk feature — build it last, with human review mandatory |
| Final pass/fail determination | **Code** (rule engine output), never the LLM directly | The LLM never gets to say "this is compliant" — it only extracts data; code decides |

**RAG:** Not needed for v1. Add it in v2/v3 to retrieve relevant UCP 600/ISBP 745 clause text and attach it as an explanation next to each flagged discrepancy ("why is this flagged" — citing the actual rule). This is a trust-building feature, not a core-functionality one — sequence it after you have real users, not before.

**How to avoid hallucinations in a financial application (non-negotiable rules):**
1. **Force structured output.** Use tool-calling/JSON schema mode, never parse free-text model output for numbers or dates.
2. **Never let the LLM do math or final compliance judgment.** Extraction only. All comparisons happen in deterministic code.
3. **Attach a confidence score to every extracted field**, and show the exact source snippet (page + highlighted region) next to each extracted value so a human can verify at a glance in under a second.
4. **Low-confidence fields must be flagged for mandatory human review** before the rule engine runs — don't silently proceed on a guess.
5. **Log every prompt + response** (audit_logs table) — you will need this the first time a user disputes a result, and it's expected in this domain regardless.
6. **Never auto-submit or auto-approve anything.** This is an advisory pre-check tool. A human always makes the final call. State this explicitly in your ToS and UI copy.

**Models/APIs to use initially:** Claude (Sonnet, vision) via the Anthropic API for all document extraction and clause interpretation.

**Open-source alternatives (for cost control once volume grows):** Tesseract OCR (free, good for clean typed text — use as first-pass filter), Donut (OCR-free document understanding transformer, more setup effort, useful if you want to reduce per-document LLM API spend at scale), LayoutLMv3 (heavier lift, only worth it once you have enough labeled data from your own correction logs to fine-tune on).

**Cost-effective startup approach:** Run every document through Tesseract first; only escalate to Claude vision when Tesseract's output confidence is low or the document is visually complex (scanned, stamped, handwritten). This alone can cut LLM API spend significantly since a large share of trade documents are clean typed PDFs.

---

## 5. DATABASE DESIGN

```sql
companies
  id, name, type (exporter|importer|freight_forwarder|bank), country, created_at

users
  id, company_id → companies.id, email, name, auth_provider_id, role, created_at

lc_transactions
  id, company_id → companies.id, created_by → users.id,
  lc_reference_number, status (draft|processing|reviewed|completed),
  beneficiary, applicant, currency, amount,
  issue_date, expiry_date, latest_shipment_date,
  created_at, updated_at

lc_documents
  id, transaction_id → lc_transactions.id,
  document_type (lc|commercial_invoice|packing_list|bill_of_lading|insurance_certificate|certificate_of_origin|inspection_certificate),
  file_url, uploaded_by → users.id, uploaded_at, ocr_status (pending|processing|done|failed)

extracted_fields
  id, document_id → lc_documents.id,
  field_name, field_value, confidence_score,
  raw_text_snippet, page_number,
  verified_by_user (bool), corrected_value (nullable)

validation_rules
  id, rule_code, rule_description,
  rule_type (date|amount|quantity|port|document_presence|description_match),
  severity_default (major|minor)

validation_results
  id, transaction_id → lc_transactions.id, rule_id → validation_rules.id,
  status (pass|fail|warning), expected_value, actual_value,
  severity, explanation, created_at

compliance_reports
  id, transaction_id → lc_transactions.id,
  compliance_score, total_checks, passed,
  major_discrepancies, minor_discrepancies, missing_documents,
  generated_at, pdf_url

audit_logs
  id, transaction_id → lc_transactions.id (nullable),
  user_id → users.id, action, entity_type, entity_id,
  before_value, after_value, timestamp
```

**Relationships:** One company has many users and many transactions. One transaction has many documents (the LC itself is also stored as a document row with `document_type = lc`). One document has many extracted fields. One transaction has many validation results, each referencing a validation rule. One transaction has one (or, if regenerated, several) compliance reports. Every mutating action writes an audit log row — this isn't optional in a financial-adjacent product.

---

## 6. DEVELOPMENT ROADMAP

| Phase | Features | Difficulty | Dependencies |
|---|---|---|---|
| **1. Foundation** | Auth, company/user model, DB schema, file upload to storage, basic dashboard shell | Low–Medium | None |
| **2. Extraction pipeline** | LC upload → AI extraction → structured fields; same for supporting docs | Medium–High | Phase 1 storage + DB |
| **3. Review/correction UI** | Side-by-side extracted field + source snippet, user correction, confidence flagging | Medium | Phase 2 |
| **4. Rule engine** | Deterministic date/amount/quantity/port/missing-doc checks | Medium | Phase 2 structured data |
| **5. Compliance report** | Report generation, scoring, PDF export | Low–Medium | Phase 4 |
| **6. Dashboard & history** | Transaction list, statuses, search | Medium | Phases 1–5 |
| **7. Billing & pilot onboarding** | Stripe integration, usage limits, pilot accounts | Low–Medium | Phase 6 |
| **8. (Post-MVP) Expanded rule coverage, semantic matching, RAG citations, teams** | — | High | Real usage data from Phase 1–7 |

---

## 7. TWO-PERSON TEAM WORK DIVISION

**Person A — Backend + AI Engineer**
Responsibilities: FastAPI backend, database schema and migrations, document processing pipeline, OCR/LLM integration, rule engine, PDF report generation, deployment/infra.

**Person B — Frontend + Product Engineer**
Responsibilities: Next.js frontend, upload flows, extraction review/correction UI, dashboard, report viewer, client-side auth integration, billing UI, onboarding UX, landing page.

**Parallelization strategy:** Person B can build against a mocked API contract (defined together in week 1) while Person A builds the real pipeline underneath it — this is how you avoid one person blocking the other.

**Week-by-week:**

| Week | Person A | Person B | Integration point |
|---|---|---|---|
| 1 | DB schema, Supabase setup, auth backend, S3/storage upload endpoint | Next.js scaffold, auth UI (Supabase client), upload UI (calling mocked endpoint), dashboard shell | Agree on API contract (OpenAPI spec) day 1 |
| 2 | Claude extraction integration for LC documents, structured JSON schema, extracted_fields storage | Extraction Review screen (built against Person A's real LC extraction endpoint by end of week) | LC upload → extraction → review, working end to end |
| 3 | Extraction for supporting docs, rule engine (date/amount/qty/port/missing-doc checks) | Supporting doc upload UI, Document Review screen, Compliance Report screen (UI) | Full pipeline: upload → extract → review → rule engine → report JSON |
| 4 | PDF report generation, deployment (Railway), bug fixes on real pilot documents | Dashboard polish, PDF export UI, onboarding flow, landing page | Full app deployed, pilot-ready |

---

## 8. FIRST 30 DAYS EXECUTION PLAN

**Week 1 — Foundation**
- Set up Supabase project (DB, auth, storage), FastAPI skeleton, Next.js skeleton
- Define API contract together (transactions, documents, extraction, validation endpoints) before writing business logic
- Company/user signup flow working end to end (even if ugly)
- Recruit 2–3 pilot companies now, not in week 4 — you need real documents early, and sales conversations take longer than you think

**Week 2 — Extraction works for one document type**
- LC upload → Claude vision extraction → structured fields stored → Extraction Review screen showing source snippet + editable fields
- Get this working for the LC document only, end to end, before adding other document types
- Start collecting real (anonymized, consented) sample LCs from your pilot contacts to test extraction against real messiness, not clean demo PDFs

**Week 3 — Full pipeline + rule engine**
- Add commercial invoice, packing list, bill of lading extraction
- Build the deterministic rule engine: date, amount, quantity, port, missing-document checks
- Compliance Report screen showing pass/fail table
- Run your pilot companies' real historical LCs (ones where you already know the outcome) through the tool to validate accuracy against ground truth

**Week 4 — Polish, deploy, first real pilot**
- PDF export
- Deploy to Railway/Vercel
- Onboard 2–3 pilot users on their next real (not historical) LC transaction
- Fix whatever breaks — it will be document-format edge cases, not code bugs
- Set up basic analytics (which fields get corrected most often — this tells you where extraction is weak)

---

## 9. CODE STRUCTURE

```
lc-precheck/
├── frontend/
│   ├── app/
│   │   ├── (auth)/login, signup/
│   │   ├── dashboard/page.tsx
│   │   ├── transactions/[id]/
│   │   │   ├── upload-lc/page.tsx
│   │   │   ├── review-lc/page.tsx
│   │   │   ├── upload-documents/page.tsx
│   │   │   ├── review-documents/page.tsx
│   │   │   └── report/page.tsx
│   │   └── settings/page.tsx
│   ├── components/ (UploadDropzone, FieldReviewRow, ReportTable, etc.)
│   ├── lib/api.ts        # typed API client matching backend OpenAPI schema
│   └── lib/supabase.ts   # auth client
│
├── backend/
│   ├── app/
│   │   ├── api/          # route handlers: transactions.py, documents.py, extraction.py, reports.py
│   │   ├── core/         # config, security, db session
│   │   ├── models/       # SQLAlchemy models mirroring the schema in section 5
│   │   ├── schemas/      # Pydantic request/response schemas
│   │   ├── services/
│   │   │   ├── extraction_service.py   # calls Claude/Tesseract, returns structured fields
│   │   │   ├── rule_engine.py          # pure deterministic validation logic — no LLM calls
│   │   │   └── report_service.py       # PDF generation (WeasyPrint)
│   │   └── workers/       # Celery tasks for async extraction jobs
│   ├── migrations/        # Alembic
│   └── main.py
│
├── ai/
│   ├── prompts/           # versioned extraction prompts per document type
│   ├── schemas/           # JSON schemas enforced via tool-calling for each doc type
│   └── eval/              # test set of sample documents + expected extraction, for regression testing prompts
│
├── docker/
│   ├── docker-compose.yml
│   ├── Dockerfile.backend
│   └── Dockerfile.frontend
│
└── docs/
    └── api-contract.md    # source of truth both devs work against in week 1
```

**Important files:** `rule_engine.py` should be pure, dependency-free, unit-testable Python with no network calls — this is your compliance logic and needs to be trustworthy and testable in isolation. `ai/eval/` matters more than it looks: every time you tweak an extraction prompt, run it against your saved sample set before shipping, or you'll silently regress accuracy on document types you're not actively testing.

---

## 10. MVP FEATURE PRIORITY

| Feature | Importance | Build Now / Later | Reason |
|---|---|---|---|
| LC upload + extraction | Critical | Now | Core value proposition entry point |
| Extraction review/correction UI | Critical | Now | Trust mechanism + your future training data |
| Supporting doc upload + extraction | Critical | Now | Can't cross-check without it |
| Date/amount/quantity/port rule checks | Critical | Now | This is the actual product — the mechanical 80% |
| Missing document detection | Critical | Now | Cheap to build, high perceived value |
| Compliance report + PDF export | Critical | Now | Deliverable users take away and act on |
| Basic auth + company accounts | Critical | Now | Can't have pilots without it |
| Confidence scoring on extraction | High | Now | Core to hallucination mitigation |
| Semantic description matching | Medium | Later | High hallucination risk, needs ground-truth data first |
| Risk/red-flag clause detection | Medium | Later | Adds liability surface before core loop is validated |
| Full UCP 600/ISBP rule library | Medium | Later | Multi-year effort; ship narrow, expand from real misses |
| RAG-based rule citations | Low | Later | Trust-building polish, not core functionality |
| Team roles/permissions | Low | Later | Not needed until multi-seat customers appear |
| Bank-side integration/SWIFT MT700 | Low | Much later | Different customer, different sales motion entirely |
| SOC2/ISO27001 | Low | Only when a bank prospect requires it | Expensive, slow, premature for exporter-first MVP |

---

## 11. STARTUP ROADMAP AFTER MVP

**Improve accuracy:** Every user correction in `extracted_fields.corrected_value` is training signal — review these weekly to find systematic extraction failures (a specific bank's LC template, a specific document format) and fix the prompt/schema for that pattern specifically, rather than trying to generalize blindly.

**Get customers:** Direct outreach to trade finance/documentation staff at SME exporters and freight forwarders — trade chambers of commerce, freight forwarder associations, and LinkedIn outreach to people with "trade finance," "documentation," or "export operations" in their title convert better than broad ads at this stage.

**Validate market:** Track repeat usage (does a company run their *second* LC through the tool) as your real PMF signal — not signups, not even first payment.

**Pricing model:** Start with pay-per-check ($20–50/check) to match the low-trust, low-commitment stage of an unproven vendor; move to monthly subscription tiers ($300/mo for a capped number of checks, higher for unlimited) once you have retained users proving repeat value — this mirrors the model in your original research doc and is standard in this vertical.

**Enterprise requirements (when you eventually approach banks or large corporates):** SOC2 Type II, ISO 27001, SSO, dedicated data residency, audit-log export, and likely an on-prem/VPC deployment option — budget this as a 6–12 month, non-trivial investment, not a checkbox.

**Security/compliance to build in from day one regardless of stage:** encryption at rest and in transit, role-based access at the company level, the audit log table from section 5 (already designed in), a data retention/deletion policy, and clear ToS language positioning this as an advisory pre-check tool, not a substitute for bank document examination.

---

## 12. RISKS & MITIGATIONS

| Risk category | Specific risk | Mitigation |
|---|---|---|
| Technical | OCR/extraction fails on poor-quality scans, stamps, handwriting | Confidence scoring + mandatory human review below threshold; escalate low-confidence docs to Claude vision even after Tesseract pass |
| Technical | Document format variability across countries/industries breaks extraction prompts silently | Maintain an eval set (section 9) and regression-test every prompt change against it |
| AI | Hallucinated field values presented as fact | Structured output only, confidence scores, source-snippet display, human sign-off gate before rule engine runs |
| AI | False negatives (missed real discrepancy) erode trust fast | Start narrow — only ship checks you can validate against real historical outcomes; don't ship "compliance score" claims you can't back with accuracy data |
| AI | Model API changes/deprecation | Abstract the LLM call behind a service interface (`extraction_service.py`) so switching providers is a contained change, not a rewrite |
| Financial domain | Liability if a user relies on a wrong "pass" and gets rejected/delayed by their bank anyway | Explicit ToS disclaiming that this is an advisory pre-check, not a compliance guarantee; never use the word "certified" or "compliant" in UI copy — use "flagged" / "no issues detected" |
| Security | Sensitive financial/trade document exposure | Encryption at rest/in transit; use an LLM API provider data-processing agreement with no training on your data; strict access controls per company |
| Regulatory | Perception creep from "advisory tool" into "compliance/regulatory determination" as marketing gets more confident over time | Keep legal review of UI/marketing copy as you scale messaging, especially once approaching bank customers where liability expectations are higher |
| Regulatory | Export control / sanctioned-party exposure if the tool ever touches sanctions/AML screening | Explicitly out of scope for this MVP — don't let scope creep pull you into sanctions-screening territory without dedicated compliance expertise |

---

**Bottom line for execution:** Ship the narrow exporter-facing pre-check tool first, validate accuracy against real historical LC outcomes from your pilot companies before making any "compliance score" claims, and treat every AI-extracted field as a draft a human confirms — not a fact the system asserts. That discipline is what separates a defensible product from a plausible-looking demo in this domain.
