# ResolveX AI

**Autonomous Business Exception Resolution**

ResolveX AI is a focused procurement-exception MVP for resolving quantity discrepancies across a purchase order (PO), goods receipt note (GRN), and supplier invoice. It uses deterministic reconciliation, an auditable workflow, simulated supplier communication, evidence-backed resolution proposals, and mandatory human approval before any financial action.

This repository is a development prototype. It does not send supplier emails, execute payments, modify an ERP ledger, or make autonomous financial changes.

## Current capabilities

- User registration and JWT-based login.
- Role-based access for `admin`, `operator`, and `reviewer` users.
- Procurement case creation and listing.
- Authenticated PDF/PNG/JPEG document upload for PO, GRN and supplier-invoice records, with file-signature validation, a 10 MB limit, persisted metadata and text extraction where supported.
- The Intake Agent consumes uploaded document text, extracts candidate PO/supplier/quantity/price fields, compares identities against the case, and routes supplier/PO identity mismatches to manual review. After correcting or replacing mismatched documents, an operator can rerun intake from the review-required state.
- Extracted document values are evidence only and never overwrite case quantities automatically; quantity differences remain visible for deterministic reconciliation.
- Deterministic PO–GRN–invoice reconciliation uses Decimal arithmetic to calculate ordered, received, invoiced and unsupported-invoice exposure values.
- Investigation retrieves active company policies and falls back to a clearly identified built-in safety policy; optional LLM output (Gemini or Ollama) is schema-validated and advisory only.
- Supplier-response analysis flags instruction-like content, extracts numeric claims for review and preserves the response as untrusted evidence.
- Evidence-backed resolution proposals include financial exposure and retain the human-approval boundary.
- Simulated supplier-response recording.
- Human approval/rejection with audit events.
- Duplicate workflow-run protection and idempotent pending-proposal retrieval.
- LangGraph state-graph orchestration for intake, reconciliation, investigation and simulated supplier communication, with SQLite checkpoints for local development and PostgreSQL-backed checkpoints for hosted deployments.
- A separate checkpointed resolution-agent graph after supplier response.
- Completed-stage output reuse and deterministic retry/resumption after a downstream agent failure when recorded inputs match exactly.
- Idempotent audit-event recording for resumed workflow stages.
- React dashboard for authentication, case creation, workflow actions, event history, and reviewer approvals.
- SQLAlchemy models and Alembic migrations.

## How the agents use the LLM (and where they must not)

Pattern: **the LLM proposes structured data, code decides, a human approves.**

| Step | LLM role | What code does regardless |
|---|---|---|
| Supplier query draft | Writes polite wording from trusted facts only | Rejects drafts with links, bank/payment language, or missing PO/quantities; falls back to a template; always appends the "simulated" notice |
| Supplier reply parsing | Extracts a schema-validated claim (position, quantities, evidence, "tries to instruct the system") | Treats the text as untrusted, runs regex injection detection in parallel, and cross-checks every claim against PO/GRN/invoice records |
| Resolution | None | A deterministic policy engine chooses one of 9 enumerated actions and computes all amounts with `Decimal`; the proposal always requires human approval and states nothing was executed |
| Investigation | Advisory risk assessment | Evidence, exposure and policy references are computed in code |

Every LLM call is validated with Pydantic, retried once with a correction hint, and falls back to a deterministic path. The trace records the provider, attempts and whether the LLM or the fallback produced each result. With `LLM_PROVIDER=disabled` (or no API key) the whole workflow still runs.

## Evaluation

`python backend/scripts/run_scenarios.py` runs 13 synthetic scenarios (including invalid LLM JSON, schema violations, a poisoned LLM claim, and prompt injection) and writes `docs/EVAL.md`. The scenarios use a scripted LLM stand-in, so they demonstrate safety properties, not real-world accuracy. The same scenarios run in CI via `pytest`.

## Demo mode

Set `DEMO_MODE=true` to enable a one-click "Try the demo" login that seeds one synthetic case. The demo user can run cases and approve proposals but cannot use admin user management. Demo access is public while enabled and shares the database records exposed by the application; use a synthetic-only database for a public demo. The demo seed case is created even if other cases already exist. See `docs/DEMO_SCRIPT.md`.

## Known limitations

- Supplier contact is simulated; there are no ERP or payment integrations.
- On Render Free, uploaded files remain in ephemeral `/tmp`. LangGraph checkpoints use the existing PostgreSQL database when `LANGGRAPH_CHECKPOINT_BACKEND=postgres`; this preserves checkpoint state across service restarts, but the Free PostgreSQL database itself expires 30 days after creation and has no backups.
- Free-tier services may sleep when idle, so the first request can be slow.
- Document field extraction is regex-based; extracted values are evidence and are never auto-applied.
- No measured accuracy, commercial savings or time-saved claims are made; results are from synthetic data only.

## Technology

- Backend: Python, FastAPI, SQLAlchemy, Alembic, Pydantic.
- Authentication: JWT and Argon2 password hashing.
- Database: SQLite for local development; PostgreSQL can be configured through `DATABASE_URL`.
- Frontend: React, TypeScript, Vite, Lucide icons.
- Workflow: LangGraph `StateGraph` orchestration with deterministic Python agent operations, SQLite checkpoints locally, and PostgreSQL checkpoints on hosted deployments.

## Requirements

- Python 3.11 or newer.
- Node.js 20.19+ or 22.12+.
- npm.

## Local setup

### 1. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Generate a strong JWT secret:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Copy the generated value into `backend/.env` as `JWT_SECRET_KEY`. Do not commit `.env` or share it. The application refuses to start with the example placeholder.

Start the API:

```bash
python -m uvicorn app.main:app --reload
```

Useful URLs:

- API: `http://127.0.0.1:8000`
- Swagger UI: `http://127.0.0.1:8000/docs`
- Health: `http://127.0.0.1:8000/health`

`LANGGRAPH_CHECKPOINT_BACKEND` defaults to `sqlite` for local development. Set it to `postgres` in hosted environments that use PostgreSQL; the same `DATABASE_URL` is used for application records and LangGraph checkpoints. For local SQLite, `LANGGRAPH_CHECKPOINT_PATH` defaults to `resolvex_checkpoints.sqlite` under `backend/`. Keep this file out of version control. `LANGGRAPH_STRICT_MSGPACK=true` restricts checkpoint deserialization to safe built-in types.

`AUTO_CREATE_TABLES=true` is intended for local development. For a deployment using migrations, set it to `false` and run `alembic upgrade head` after configuring the database.

### 2. Create the first administrator

In a second terminal:

```bash
cd backend
source .venv/bin/activate
python create_admin.py
```

The script asks for the administrator email, name, and password. Use a unique email and a password of at least 12 characters. Do not create an administrator through the public registration form; public registrations receive the `operator` role.

### 3. Frontend

In another terminal:

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Open the URL printed by Vite, normally `http://localhost:5173`.

The frontend sends bearer tokens to the backend. The API base URL can be changed through `VITE_API_BASE_URL` in `frontend/.env`.

## Run the tests

From the project root with the backend virtual environment active:

```bash
python -m pytest -q
```

The same command also works from `backend/`.

From `backend/` with the virtual environment active:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
```

The tests use an isolated in-memory SQLite database for application records and a per-test SQLite checkpoint file for LangGraph state. They use synthetic data.

## Document intake

From a selected case, operators can upload a PDF, PNG or JPEG and classify it as a purchase order, goods receipt or supplier invoice. Files are stored under `backend/uploads/` and excluded from version control. Uploads are limited to 10 MB and checked against their file signatures. Text-based PDFs are parsed with pypdf. PNG/JPEG OCR uses Pillow and pytesseract and requires the Tesseract system binary. Scanned PDFs do not yet receive OCR; they are flagged for manual review. Extracted text is stored as untrusted evidence and is never automatically applied to case quantities. This prototype does not include malware scanning or production document-retention controls; do not upload sensitive real-world documents.

## Demonstration workflow

1. Sign in with the administrator created by `create_admin.py`, or register an operator account from the sign-in screen.
2. Create a case with PO, GRN, and invoice quantities.
3. Select the case and run reconciliation.
4. For a discrepancy, record a simulated supplier response.
5. Prepare a resolution proposal.
6. Sign in as an administrator or reviewer and approve/reject the proposal.
7. Inspect the case event history.

A synthetic example is:

- PO quantity: 1,000
- GRN quantity: 800
- Invoice quantity: 1,000
- Expected variance: 200 units between GRN and invoice.

Approval changes the case status only. It does **not** execute payment or change an external financial system.

## API endpoints

### Authentication

- `POST /api/auth/register`
- `POST /api/auth/login`
- `GET /api/auth/me`

### Cases

- `POST /api/cases`
- `GET /api/cases`
- `GET /api/cases/{case_id}`
- `POST /api/cases/{case_id}/run`
- `GET /api/cases/{case_id}/events`
- `GET /api/cases/{case_id}/messages`
- `GET /api/cases/{case_id}/agent-runs`
- `POST /api/cases/{case_id}/supplier-response`
- `POST /api/cases/{case_id}/prepare-resolution`

### Approvals and users

- `GET /api/approvals` (admin/reviewer)
- `POST /api/approvals/{approval_id}/decision` (admin/reviewer)
- `GET /api/users` (admin)
- `POST /api/users` (admin)

All case and approval endpoints require a valid bearer token and the appropriate role.

## Continuous integration

GitHub Actions runs the backend test suite, verifies a fresh SQLite Alembic migration, and builds the frontend on pushes and pull requests targeting `main`.

## Current limitations and next milestones

The repository is a hackathon MVP, not a production procurement platform. LangGraph orchestration, local SQLite checkpoints, and an optional PostgreSQL checkpoint backend are implemented; the hosted PostgreSQL checkpoint path still needs live restart/recovery acceptance testing. These items remain:

1. Malware scanning, scanned-PDF OCR, document authenticity checks and production document-retention controls.
2. Multi-worker-safe execution locking/idempotency and a tested backup/restore process for checkpoint tables.
3. Supplier email integration and verified supplier identity/communication channels.
4. Policy authoring/version management and richer source-level evidence citations.
5. Database-level tenancy and organization-scoped authorization.
6. Background workers, operational telemetry and production failure recovery.
7. Backup and restore automation, production observability and operational recovery runbooks.
8. Broader test coverage, penetration testing, dependency scanning and load testing.
9. Production document retention, privacy controls, access logging and operational recovery procedures.
10. Formal customer validation and procurement-system integrations.

## Safety boundaries

- Sample data must be synthetic.
- Supplier responses are untrusted input and cannot override trusted company policy.
- Financial quantities are reconciled deterministically; an LLM must not become the source of truth for financial arithmetic.
- Missing evidence is not treated as completion.
- Human approval is mandatory before any future financial action.
- Financial execution, payments, bank-detail changes and ledger updates are not implemented.
- Do not use real supplier/customer information or deploy to production until authentication, authorization, tenancy, encryption, retention, monitoring and security reviews are complete.

## Project scope

The MVP remains limited to purchase-order, goods-receipt and supplier-invoice discrepancy resolution. It is not an ERP replacement and does not include unrelated procurement, finance or inventory features.

## Agent intelligence and safety (upgrade)

- **Document intelligence:** `POST /api/cases/{case_id}/analyze-documents` parses common PO/GRN/invoice labels from extracted PDF/OCR text. The LangGraph Intake Agent also consumes uploaded documents during workflow execution, records candidate values in its persisted trace, and blocks the workflow for manual review when supplier or PO identity mismatches are detected. Candidate values are never silently applied.
- **Financial reconciliation:** deterministic `Decimal` arithmetic calculates ordered, received and invoiced values plus the value of invoiced-but-unreceived units. The LLM is never used for financial calculations.
- **Policy-aware investigation:** active `company_policies` records are normalized from the actual SQLAlchemy model fields and retrieved for the investigation context. If none exist, a clearly identified built-in safety baseline is used. LLM output is optional, schema-validated and advisory only.
- **Supplier prompt-injection defense:** supplier responses are treated as untrusted evidence. Multiple instruction-like patterns are flagged, numeric claims are surfaced for review, and the resolution proposal explicitly states that supplier instructions cannot override policy or approval controls.
- **Auditability:** document analysis is recorded as an event; existing agent-run records retain structured inputs and outputs.

### Additional tests

The suite includes tests for financial exposure, document-field extraction and mismatch detection, supplier prompt-injection detection, and resolution safety. The project also includes GitHub Actions CI, a backend Dockerfile, Docker Compose with PostgreSQL, and deployment instructions in `DEPLOYMENT.md`.

## Important limitations

Document extraction uses label-based parsing, not a general-purpose document-understanding model. It can miss fields or misread ambiguous layouts; always verify extracted values against the source document. The supplier channel remains simulated. No external supplier message, ERP write, payment, or ledger update is executed. Ollama is an optional local investigation aid; when unavailable or its output fails validation, deterministic safeguards remain in force. The upgraded release candidate must be deployed and independently tested before its newly added features can be described as live. The previously deployed v22 service is a separate release.


## Hosted inference and public demo

The investigation client supports `LLM_PROVIDER=ollama`, `LLM_PROVIDER=gemini`, or `LLM_PROVIDER=disabled`. For hosted deployment, configure `LLM_PROVIDER=gemini`, `GEMINI_API_KEY`, and `GEMINI_MODEL`. Gemini output is parsed as JSON and validated with the same Pydantic schema; network, quota, and validation errors fall back to deterministic assessment. The model is advisory only and cannot change financial calculations or approvals.

A Render Blueprint is provided in `render.yaml`; see `DEPLOY_RENDER.md` for setup and free-tier limitations. Confirm current model availability and quotas in your own Google AI Studio project before deployment.
