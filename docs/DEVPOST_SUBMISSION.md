# Devpost submission text (edit to match what you actually deployed)

**Tagline:** Safe, recoverable, human-in-the-loop resolution of procurement exceptions.

**What it does.** ResolveX investigates mismatches between purchase orders, goods receipts and supplier invoices. It reconciles quantities and exposure in deterministic code, applies company policy, drafts a supplier clarification, parses the supplier's reply into a structured claim that is cross-checked against records, and proposes one of nine enumerated resolution actions. A human must approve every proposal; nothing is paid, posted or sent.

**How it is built.** FastAPI, SQLAlchemy/Alembic, PostgreSQL or SQLite, LangGraph with SQLite checkpoints locally and an optional PostgreSQL-backed checkpoint store for hosted deployments, React + TypeScript. Agent runs use execution fencing and recovery logic; the hosted checkpoint store must be restart-tested before claiming durable production recovery. Inputs and outputs are stored and shown in an in-app trace.

**The agentic pattern.** The LLM proposes structured data; code decides; a human approves. LLM output is Pydantic-validated, retried once, cross-checked against trusted records, and replaced by a deterministic fallback on any failure. Supplier text is untrusted: regex and LLM injection signals both escalate to review.

**Proof.** Automated backend regression tests, 13 synthetic evaluation scenarios (docs/EVAL.md) covering LLM timeouts, invalid JSON, schema violations, a poisoned LLM claim and prompt injection, plus GitHub Actions CI on pushes and pull requests. Run the full suite on the submission commit and update this statement only with the actual result.

**Limitations (stated up front).** Synthetic data only; supplier contact simulated; no ERP integration; regex document extraction; free-tier hosting may be slow on first load. No accuracy, savings or time-saved claims are made.

**Third-party tools.** List every library, model and API you used (Gemini/Ollama if enabled, LangGraph, FastAPI, SQLAlchemy, React, Vite, Lucide).
