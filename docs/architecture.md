# ResolveX AI — architecture and safety summary

## Problem and bounded scope

ResolveX AI resolves procurement exceptions where a purchase order, goods receipt and supplier invoice disagree. The MVP is deliberately limited to PO/GRN/invoice discrepancy intake, evidence gathering, simulated supplier clarification, a resolution recommendation and human approval. It does not contact suppliers or execute payments, ERP writes or ledger changes.

## Execution flow

1. **Intake:** validate structured case inputs and preserve uploaded source documents. Extracted text is parsed into candidate PO number, supplier, quantity, unit price and document identifiers. Cross-document mismatches are surfaced as warnings. Candidate fields are never silently written to the case.
2. **Reconciliation:** compare ordered, received and invoiced quantities. Python `Decimal` computes monetary values and unreceived-invoiced exposure. The LLM cannot alter this result.
3. **Investigation:** collect record evidence and active company policy rows. If no policy rows are configured, apply a clearly labelled built-in safety baseline. An optional Gemini or local Ollama assessment can add possible causes and checks; Pydantic validation rejects malformed output. The deterministic policy and evidence remain authoritative.
4. **Communication:** draft a simulated supplier clarification with an optional schema-validated Gemini/Ollama call and parse supplier replies into structured claims. Inbound responses remain untrusted evidence; claims are cross-checked against procurement records. Instruction-like text is flagged and cannot change quantities, policy, approval status or financial controls.
5. **Resolution:** prepare an evidence-backed recommendation. Financial processing for unsupported quantities is held pending corrected invoice or additional receipt evidence. A human reviewer must approve or reject. Approval is not payment execution.
6. **Supervisor:** LangGraph routes the workflow, checkpoints state, and coordinates resumable agent execution. SQL uniqueness constraints and execution fencing protect against duplicate active runs and stale workers. Audit events record transitions.

## Trust boundaries

- Uploaded documents and supplier messages are untrusted inputs.
- Extracted document values are suggestions requiring human verification.
- Model-generated text is advisory and schema-validated.
- Financial calculations are deterministic Python `Decimal` operations.
- Only authenticated users with the relevant role can run cases or make approval decisions.
- No model or supplier message can authorize payment or bypass human approval.

## State and persistence

FastAPI exposes the API; SQLAlchemy persists cases, procurement records, documents, agent runs, approvals, messages and audit events. SQLite is the local-development default. PostgreSQL is supported through `DATABASE_URL`; Docker Compose includes PostgreSQL. LangGraph uses SQLite checkpoints locally and can use `PostgresSaver` when `LANGGRAPH_CHECKPOINT_BACKEND=postgres` is set in a hosted PostgreSQL environment. Verify checkpoint recovery after deployment and restart. Uploaded files remain on the configured upload filesystem; Render Free storage is ephemeral.

## Failure handling

- Optional Ollama connection failures, timeouts and invalid structured responses fall back to deterministic investigation.
- Stale agent runs are recovered by the supervisor after the configured timeout.
- Agent completion is fenced so a stale worker cannot overwrite a recovered run.
- Partial workflow progress is checkpointed and completed outputs can be reused when their inputs match.
- Approval creation is protected against duplicate pending approvals.

## Run and verify

See `README.md` for local setup, `DEPLOYMENT.md` for Docker/hosting steps, and `.github/workflows/ci.yml` for the automated backend and frontend build checks.


## LLM boundary (added)

`services/structured_llm.py` is the only path to the model for new features. It validates against a Pydantic schema, retries once with a correction hint, and returns `None` plus metadata on failure so callers use deterministic fallbacks. `agents/communication.py` parses supplier replies into a `SupplierClaim` and cross-checks it against trusted records. `services/resolution_policy.py` is a rule engine that selects one of nine actions and computes amounts with `Decimal`; the LLM never sets an action or an amount. The resolution agent run stores the decision and the supplier-response analysis so the trace shows exactly what drove the proposal.

## Hosted checkpoint backend

When `LANGGRAPH_CHECKPOINT_BACKEND=postgres` is configured, LangGraph checkpoint state is stored in the PostgreSQL database referenced by `DATABASE_URL`. This avoids relying on the Render Free instance filesystem for graph checkpoints. Local development defaults to SQLite. The hosted backend is implemented in this release but still requires live restart/recovery acceptance testing.
