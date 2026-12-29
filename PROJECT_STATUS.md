# ResolveX AI — Project Status

## Reviewed baseline

The uploaded archive contained a backend foundation (FastAPI, SQLAlchemy models, Alembic migrations, JWT/RBAC scaffolding, deterministic reconciliation and separate agent modules) and a minimal React dashboard. The frontend did not include an authentication flow or forms for creating cases, recording supplier responses or preparing/deciding approvals. The uploaded archive also included local `.env`, SQLite databases, Python virtual environments, `node_modules`, caches and build outputs.

## Completed in this update

- Added strong JWT-secret validation and a complete environment example.
- Replaced the unavailable password-hashing import with Argon2 directly.
- Restricted admin-created user roles to `admin`, `operator` and `reviewer`.
- Added safe handling for duplicate registrations/user creation.
- Added login/session UI and bearer-token API requests.
- Added case creation to the frontend.
- Added workflow, supplier-response, resolution-proposal and reviewer-approval actions to the frontend.
- Added APIs to inspect supplier communication records and agent execution records.
- Integrated intake, reconciliation, investigation and communication agents into the supervisor workflow.
- Added persistent `AgentRun` records for the executed agents and resolution proposal.
- Added completed-stage output reuse when retry inputs match exactly.
- Added supervisor resumption after a downstream agent failure; completed earlier stages are not rerun.
- Added idempotent stage audit-event recording so retries do not duplicate successful-stage events and can restore an event missing after a process interruption.
- Added a test proving an investigation failure can be retried while intake and reconciliation outputs are reused.
- Added a test proving changed inputs do not reuse a prior completed output.
- Added agent-specific output-shape checks before accepting or reusing persisted outputs.
- Added a test proving malformed completed output is not reused.
- Tightened agent-specific output validation to reject empty text, malformed evidence, non-string discrepancy entries, boolean numeric values and non-finite reconciliation variances.
- Added a communication-stage failure/retry test proving completed upstream agents are reused and only one supplier draft is created.
- Added a stale-run recovery integration test proving an abandoned intake run is marked failed and the stage is safely retried.
- Added explicit resolution-agent execution tracking, including persisted inputs, successful outputs, failure details and retry attempts.
- Resolution preparation now reuses a valid completed investigation output with matching inputs rather than rerunning investigation unnecessarily.
- Added an API test proving a failed resolution attempt is recorded, can be retried, and does not duplicate the completed investigation stage.
- Added simulated supplier clarification drafts; no email is sent.
- Added status checks to prevent repeated workflow execution and duplicate sequential proposal creation.
- Added a conditional atomic update for approval decisions to prevent approval replay.
- Added validation for positive ordered quantity, normalized currency and nonblank text.
- Added API tests for authentication, roles, reconciliation workflow, supplier responses, agent records, proposal idempotency and approval replay.
- Rewrote setup instructions and architecture documentation.
- Removed local secrets, databases, virtual environments, dependencies and generated outputs from the deliverable archive.

## LangGraph integration completed in this update

- Added `langgraph` and `langgraph-checkpoint-sqlite` as backend runtime dependencies.
- Added a LangGraph `StateGraph` for intake, reconciliation, investigation and communication, with conditional stop paths for invalid intake and matched cases.
- Added a separate checkpointed resolution graph after the supplier response is recorded, preserving the human-approval boundary.
- Added a SQLite checkpointer with strict msgpack deserialization and a configurable `LANGGRAPH_CHECKPOINT_PATH`.
- Workflow thread IDs include a case ID and SHA-256 input fingerprint so changed inputs do not reuse an unrelated graph checkpoint.
- Graph state contains JSON-compatible data only; SQLAlchemy sessions and ORM objects remain outside persisted checkpoint state.
- Database-backed `AgentRun` records remain the source of truth for agent inputs/outputs. If a database commit succeeds before a graph checkpoint is saved, a retried node can reuse a valid completed run with matching inputs.
- Stale running agent records are recovered before supervisor/resolution retries, and active running records block another execution.
- Updated retry tests to create a new Supervisor instance between failed and resumed invocations, exercising persisted graph state.
- SQLite checkpointer is intended for local/single-process MVP use; it is not multi-worker locking or distributed coordination.

## Verification performed

- Backend automated tests: **18 passed** from both the backend directory and project root using a local LangGraph API-compatible test shim. The actual LangGraph 1.3.6 / SQLite checkpointer integration still requires execution in the user's installed environment; the shim does not replace that validation.
- Python compilation, including the new LangGraph workflow module: passed.
- Fresh SQLite Alembic upgrade: passed in the earlier baseline; no application-table migration was required for the separate LangGraph checkpoint database.
- `alembic check`: no new upgrade operations detected.
- Python compilation: passed.
- Frontend production build on the user's Mac: passed.
- Added GitHub Actions CI for backend tests, fresh SQLite migrations, and frontend production build.
- Alembic migration on a fresh SQLite database: passed; current revision is `0ca23d25d6a5` (head).
- Frontend TypeScript check: passed using the environment's installed TypeScript 5.8.3.
- Vite production bundle: successfully verified by the user on their Mac after `npm ci` and `npm run build` (Vite 8.4.5; 1,568 modules transformed; no dependency vulnerabilities reported by npm).

## Estimated completion

These are engineering estimates, not measured test coverage or a guarantee of production readiness.

| Area | Estimate | Notes |
|---|---:|---|
| Project structure and data model | 80% | Core entities and migrations exist; procurement CRUD and document linking remain incomplete. |
| Deterministic case workflow | 80% | Main quantity-discrepancy path and downstream retry/resumption work; broader exception and concurrency paths remain. |
| Authentication and RBAC | 70% | JWT, Argon2 and role gates are present; no tenant isolation, rate limiting, verification or recovery flows. |
| Frontend MVP | 75% | Auth, case creation, workflow and approval UI implemented; production bundle needs target-machine verification. |
| Agent orchestration | 68% | Five agent stages are now orchestrated through LangGraph graphs with local SQLite checkpoints, deterministic output reuse and retry/resumption. Multi-worker-safe locking and PostgreSQL-backed checkpointing remain. |
| Integrations and document intake | 10% | Supplier communication is simulated; OCR, upload pipeline and real supplier connector remain. |
| Automated tests | 65% | Eighteen tests are included for investigation, communication and resolution failure/retry, stale-run recovery, input mismatch, malformed output and graph thread fingerprinting. The full suite must be run against the installed LangGraph package on the user's Mac; concurrency, security and broader integration testing remain. |
| Production readiness | 20% | Not suitable for real procurement/customer data yet. |

**Overall structured-data MVP estimate: approximately 70% complete.** This means the core demo path is substantially implemented; it does not mean the project is 65% production-ready.

## Remaining work before a credible external pilot

1. Add procurement record creation/import and verify linked PO/GRN/invoice relationships.
2. Implement document upload, file validation, OCR and structured extraction with human correction.
3. Add versioned policy management and evidence references.
4. Replace local SQLite checkpointing with a production checkpoint store and implement database-level multi-worker locking, idempotency keys and concurrency tests.
5. Add organization/tenant isolation and security controls.
6. Add a real supplier connector only after identity, audit and approval controls are in place.
7. Add broader tests, security review, observability, backups and production deployment.
8. Run the frontend install/build on the user's Mac and smoke-test browser-to-API workflows.

## Safety note

The project is a development prototype. It must not be used with real supplier/customer data or connected to payment, bank-detail or ERP write operations without a full security, privacy, authorization and operational review.


## Follow-up correction — resolution graph state schema

- Declared `reconciliation` in `ResolutionState`, matching the initial state passed to the resolution graph and the field read by its investigation node.
- Added a focused schema regression test covering all state fields consumed or returned by the resolution graph.
- This corrects a schema mismatch found during source review. The actual LangGraph runtime suite must still be run in the project's installed environment; this archive does not claim that the user's local test suite has passed after this correction.


## Checkpoint restart-resumption regression test

- Added a focused LangGraph test that forces a downstream node failure, closes the SQLite checkpointer connection, reconstructs the graph, and invokes it again with the same thread ID.
- The test asserts the completed upstream node is not executed twice and the failed downstream node resumes successfully from persisted state.
- This test must be run against the installed LangGraph 1.3.x and SQLite checkpointer packages on the target machine; local source compilation alone does not verify runtime checkpoint semantics.


## Update — archive review and migration hardening

- Reviewed the latest uploaded source archive. The approval decision endpoint already uses a conditional update from `pending`, and its API test verifies that a replay receives HTTP 409.
- The database has partial unique indexes limiting each case to one running agent execution and one pending approval. Existing tests verify the constraints directly, but do not yet exercise simultaneous HTTP requests.
- Hardened migration `7a2c91e4b6d8` to inspect existing index names and create only missing indexes. This avoids the duplicate-index failure caused by the initial migration creating indexes from current SQLAlchemy metadata.
- Stale-run recovery remains timeout-based. It is suitable only for the local/single-process MVP and does not provide a fencing-token guarantee against an original worker that continues after being marked stale.
- The clean source archive excludes `.env`, SQLite databases, backups, virtual environments, dependency folders, caches and macOS metadata.
- This archive review does not claim that the migration has been rerun or that API-level concurrent-request tests have passed on the user's machine.


## API-level concurrency test addition (v12)

- Changed the pytest fixture from a single-connection in-memory SQLite database to a temporary file-backed SQLite database so concurrent test sessions use independent database connections.
- Added a deterministic route-handler concurrency test for two simultaneous case-run requests. The first request holds a committed `running` AgentRun while the second attempts to create another; the partial unique index must reject the second request and the API handler must return HTTP 409.
- The test verifies that exactly one execution record exists and that it completes.
- This test has been added but must be run in the project's full local environment before marking API-level concurrency verified.


## Update — execution fencing and final source review

- Added shared conditional execution-finalization helpers in `backend/app/services/agent_execution.py`.
- Agent completion now updates an `AgentRun` only when that exact run is still in `running` state. A worker whose run was marked failed during timeout recovery can no longer overwrite that run with a late successful result.
- Agent failure updates are also conditional on the run still being `running`, preventing a late exception from overwriting an already completed or recovered run.
- Applied the same conditional finalization to the investigation and resolution nodes in the LangGraph resolution workflow.
- Added two regression tests for stale-worker completion rejection and completed-run immutability.
- The existing archive already contained a deterministic simultaneous case-run API test; this was confirmed during the latest source inspection. The earlier review statement that this test was absent was incorrect.
- Local validation in the packaging environment: Python compilation and AST parsing passed for all 40 application/test Python files. The two new fencing behaviours were exercised directly against a temporary SQLite database and passed.
- The full pytest suite and real LangGraph checkpoint integration were not run in the packaging environment because the LangGraph packages were unavailable and network package installation was blocked. Run the full suite in the project's configured virtual environment before treating the new regression tests as fully verified.
- This remains a structured-input hackathon MVP. OCR/document extraction, live supplier communication, ERP/payment execution, production multi-worker coordination, and deployment to a public environment are not implemented and must not be represented as completed.


## Update — atomic stale recovery hardening (v14)

- Stale-run recovery now uses a conditional SQL UPDATE requiring the exact AgentRun to remain `running` and to be older than the configured cutoff. This prevents a recovery process from overwriting a run that completed between candidate selection and recovery.
- Recovery and worker completion/failure now share conditional state transitions, so a late worker cannot overwrite a recovered or completed execution.
- Added a regression test for atomic stale recovery and late-worker rejection.
- Current source tree contains 27 pytest test functions, including the existing simultaneous case-run API test and approval replay test.
- Packaging-environment validation: `compileall` passed; direct SQLAlchemy/SQLite validation of recovery, completion, and late-worker fencing passed.
- Full pytest and LangGraph checkpoint integration still require execution in the user's local virtual environment. No claim is made that all 27 tests have passed in this packaging environment.
- Approval replay is covered sequentially; a true simultaneous approval-decision integration test remains an additional hardening opportunity.
- OCR ingestion, live supplier messaging, ERP/payment execution, public deployment, and production multi-worker coordination remain outside the implemented MVP.

## v16 supplier-response and approval evidence hardening

- Resolution preparation now requires a non-empty recorded inbound supplier response.
- Human approval decisions now verify that the latest recorded supplier response is present verbatim in the proposal; legacy or stale proposals without that evidence are blocked.
- The dashboard disables resolution preparation until an inbound supplier response has been recorded and explains the prerequisite.
- Added regression tests for proposal creation without supplier evidence and approval of a legacy proposal without supplier evidence.
- Static Python compilation passed in the packaging environment. Full pytest execution could not be performed there because LangGraph is unavailable and package-index DNS/network access is blocked. The complete suite must be rerun in the user's existing v15 virtual environment after extracting v16.


## v17 document intake milestone

- Added authenticated uploads for PDF, PNG and JPEG documents classified as purchase order, goods receipt or supplier invoice.
- Enforced a 10 MB request limit, extension/MIME allowlist and file-signature checks.
- Stored uploaded files under `backend/uploads/` with generated filenames and persisted metadata in the existing `case_documents` table.
- Added text extraction for text-based PDFs using pypdf and optional image OCR using Pillow/pytesseract plus the Tesseract system binary.
- Encrypted PDFs, scanned PDFs without OCR support, empty OCR results and unavailable OCR are marked for manual review.
- Extracted text is stored as untrusted evidence and never automatically updates PO, GRN or invoice quantities.
- Added dashboard controls to upload and inspect procurement documents.
- Added API regression tests for document persistence and file-signature rejection.
- No schema migration is required because the existing `case_documents` table already has the required columns.
- Malware scanning, scanned-PDF OCR, field-level extraction/mapping, human correction workflow, and production retention controls remain incomplete.
- Full pytest and frontend build must be run in the user's local environment; this packaging environment does not have LangGraph installed.

## Upgrade package — document intelligence, financial exposure and safety

This package adds deterministic financial exposure calculations, label-based candidate extraction from uploaded document text, supplier/PO mismatch warnings, active company-policy retrieval for investigation, supplier-response prompt-injection flagging, frontend document-analysis action, additional regression tests, CI, Docker and deployment documentation.

These additions do not make the system production-ready. Document extraction remains heuristic and requires human verification; supplier communication is simulated; Ollama is optional; and a public deployment must still be provisioned and tested by the project owner.


## Follow-up repair and workflow integration

- Normalized built-in and database-backed policy records to the same investigation schema; fixed the fallback `KeyError` observed in the user's full pytest run.
- Updated the recovery test double for the investigation agent's optional database argument.
- Connected uploaded documents to the LangGraph Intake Agent. Persisted intake outputs now include extracted candidate fields and mismatch warnings; supplier/PO identity mismatch routes the case to manual review without applying candidate values.
- Corrected the resolution-preparation path to include unit price and currency in financial exposure calculations.
- Expanded supplier instruction-injection patterns and tests.
- Added a production frontend container served by Nginx and API health checks in Docker Compose.
- Added Alembic migration and schema-drift checks to GitHub Actions.
- Python compilation and direct smoke checks passed in the packaging environment. The complete LangGraph-integrated pytest suite must be rerun in the user's configured environment; no full-suite pass is claimed here.
