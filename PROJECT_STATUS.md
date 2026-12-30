# ResolveX AI — current release status

## Release scope

ResolveX AI is a bounded procurement-exception prototype for purchase-order, goods-receipt and supplier-invoice quantity discrepancies. It performs evidence intake, deterministic reconciliation, policy-aware investigation, simulated supplier clarification, structured supplier-response interpretation, deterministic resolution recommendation and mandatory human approval.

The system does not send supplier communications, post to an ERP/ledger, or execute payments. All supplied case data and evaluation scenarios are synthetic.

## Implemented

- FastAPI backend, React + TypeScript frontend, SQLAlchemy persistence and Alembic migrations.
- JWT authentication and role checks for administrators, operators, reviewers and a restricted demo role.
- PO/GRN/invoice case creation, document intake and human verification of extracted candidate fields.
- Deterministic Decimal-based reconciliation and financial exposure calculation.
- Policy-aware investigation with optional schema-validated Gemini/Ollama assessment and deterministic fallback.
- LLM-assisted supplier clarification drafting and supplier-response claim extraction, both validated against Pydantic schemas with deterministic fallbacks.
- Supplier content treated as untrusted evidence, with injection detection and deterministic cross-checks against procurement records.
- Deterministic policy engine with nine enumerated resolution actions. The LLM cannot choose actions, compute financial values or approve proposals.
- Human approval/rejection, audit events, persisted agent traces, execution fencing and recovery tests.
- One-click synthetic demo mode; its seed case is created even when other cases already exist.
- GitHub Actions workflow for backend checks, migrations, scenario evaluation and frontend build.

## Checkpoint storage

- Local development and tests default to SQLite checkpoints.
- Hosted deployments can set `LANGGRAPH_CHECKPOINT_BACKEND=postgres` to store LangGraph checkpoints in the same PostgreSQL database configured by `DATABASE_URL`.
- The PostgreSQL checkpointer code and Render configuration are included in this release, but must be verified after deployment by running a case and confirming its checkpoint can be resumed after an application restart.
- Render Free PostgreSQL is temporary storage: it expires after 30 days and does not include backups. Do not use this prototype with real procurement data.

## Verification in this packaging environment

- Python `compileall` across backend app, tests and scripts: passed.
- Render Blueprint YAML parse: passed; it references the existing `resolvex-api`, `resolvex-frontend` and `resolvex-db` resource names.
- Synthetic scenario evaluation: **13/13 passed**. These scenarios use a scripted LLM stand-in and prove fallback, validation, cross-check and approval invariants; they do not measure live model accuracy.
- Full pytest suite: not rerun in this packaging environment because LangGraph packages were unavailable and package-index DNS access failed. Run it in the project's configured environment before deployment.
- Frontend production build: not rerun in this packaging environment because npm dependency installation did not complete. Run `npm ci && npm run build` before deployment.
- Live Gemini request, upgraded Render deployment and PostgreSQL checkpoint restart test: pending owner-side verification.

## Known limitations

- Supplier communication is simulated; no actual supplier email is sent.
- No ERP, accounts-payable or payment integration exists.
- Document-field extraction is label/regex based and requires human verification; scanned PDFs may require manual review.
- Demo mode is public while enabled and exposes the records available to the demo role. Use a synthetic-only database for public access.
- Render Free services can spin down, and Free PostgreSQL expires after 30 days without backups.
- Organization tenancy, production document controls, backup/restore runbooks, security review and load testing are not complete.

## Release checklist

- [ ] Run the full backend pytest suite on the submission commit.
- [ ] Run the frontend production build on the submission commit.
- [ ] Verify the user's Gemini API key can call `gemini-3.5-flash-lite`.
- [ ] Deploy to the existing Render services without creating a second database.
- [ ] Confirm `LANGGRAPH_CHECKPOINT_BACKEND=postgres` and verify checkpoint recovery after restart.
- [ ] Complete the live demo workflow and record the walkthrough.
- [ ] Submit the live URL, public repository, video and accurate technical description.
