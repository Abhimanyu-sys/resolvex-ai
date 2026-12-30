# ResolveX AI upgrade notes

## Included in this package

- Decimal-based three-way reconciliation with ordered, received, invoiced and unsupported-invoice exposure values.
- Label-based extraction of procurement fields from previously extracted PDF/OCR text.
- Cross-document supplier and PO mismatch warnings.
- Authenticated document-analysis endpoint and dashboard action; extracted values remain suggestions and are not automatically applied.
- Investigation context enriched with active company policy records, deterministic evidence, financial exposure and supplier-response security signals.
- Supplier response instruction-injection detection and explicit untrusted-evidence treatment in resolution proposals.
- Expanded dashboard agent trace showing persisted inputs, outputs, failures and timestamps.
- Regression tests for financial calculations, document parsing, mismatch detection and supplier injection.
- GitHub Actions backend/frontend CI workflow, backend Dockerfile, PostgreSQL Docker Compose stack, architecture summary and deployment guide.

## Verification performed in this build environment

- Python source compilation: passed.
- Five direct core checks: passed.
- Isolated pytest run for the new core regression tests: **10 passed**.
- Full backend test suite: not run because this build environment could not install the repository's LangGraph dependencies (package index/network DNS unavailable).
- Frontend production build: not run because npm dependencies were not present in the build environment and npm offline cache did not contain Vite.
- Public deployment: not performed; this requires the owner's hosting account, environment secrets and persistent storage configuration.

Run the complete backend and frontend checks on the Mac using the commands in `README.md` before submission. The new code does not remove the need for human verification of extracted fields or human approval of resolution proposals.


## Follow-up repair and integration pass

- Fixed the built-in investigation policy schema so fallback policy records use the same normalized field names as database-backed `CompanyPolicy` records. The prior package could raise `KeyError: 'name'` when no active database policy existed.
- Added policy normalization for both SQLAlchemy model instances and dictionary records, and expanded policy-reference metadata.
- Updated the investigation recovery test double to accept the `db` and supplier-response arguments introduced by the agent interface.
- Integrated uploaded `CaseDocument` text into the actual LangGraph Intake Agent. The agent now persists extracted candidate values and document warnings in its `AgentRun` output.
- Added a manual-review stop path when uploaded documents identify a different supplier or PO number from the selected case. Quantity variance itself remains a discrepancy for reconciliation, not an identity mismatch.
- Added tests for three-document intake evidence, identity-mismatch blocking, database policy normalization, and supplier instruction injection.
- Corrected resolution preparation to pass the case unit price and currency into deterministic reconciliation, so resolution proposals carry the actual unreceived-invoiced exposure instead of a zero-value default.
- Added an API assertion that a 200-unit variance at USD 12.50 per unit is represented as USD 2,500.00 in the proposal.
- Updated Docker Compose to build the frontend for production and serve it using Nginx. Added frontend container files and an API health check.
- Extended CI to run Alembic upgrade and schema-drift checks before pytest.
- Local validation in this build environment: Python compilation and direct smoke checks for document-driven intake, identity mismatch blocking, default policy normalization, injection detection, and USD 200.00 exposure passed. Full pytest still requires the project's installed LangGraph dependencies on the target machine; package-index access is unavailable in this environment.
- Allowed operators to rerun the intake workflow from `DOCUMENT_REVIEW_REQUIRED` after replacing/correcting mismatched documents; the workflow re-analyzes the current document IDs and still blocks if identity mismatches remain.


## Superseding upgraded release candidate

The later upgraded package adds validated Gemini/Ollama supplier drafting and reply extraction, a deterministic nine-action resolution policy, a scripted 13-scenario evaluation harness, demo mode, PostgreSQL-backed LangGraph checkpoint support and updated deployment guidance. See `PROJECT_STATUS.md` for the current verification boundary. Do not treat historical test counts in this file as the current release candidate's results.
