# v22 deployment history and upgraded release notes

The v22 application was previously deployed by the project owner to the existing Render services:

- API: `https://resolvex-api-27cl.onrender.com`
- Frontend: `https://resolvex-frontend-11m3.onrender.com`
- PostgreSQL resource: `resolvex-db`

The upgraded package in this repository is a subsequent release candidate. It has **not** been deployed by this packaging run. Update the existing Render services and preserve the existing `resolvex-db` resource; do not create a second Blueprint instance or a duplicate database.

## Upgraded release additions

- Optional Gemini REST inference alongside local Ollama.
- Schema-validated supplier message drafting and supplier-response claim extraction with deterministic fallbacks.
- Deterministic resolution policy engine with nine enumerated actions and human approval.
- Agent trace includes supplier analysis and resolution decision evidence.
- Synthetic scenario evaluation harness and demo-mode seed case.
- PostgreSQL-backed LangGraph checkpoint option via `LANGGRAPH_CHECKPOINT_BACKEND=postgres`.
- Updated CI, deployment instructions and judge-facing demo/submission documentation.

## Verification boundary

The package's Python syntax/configuration checks and scripted evaluation scenarios were run in the packaging environment. The full pytest suite, frontend production build, live Gemini request, upgraded Render deployment and PostgreSQL checkpoint recovery after restart still require verification in the owner's development and hosting accounts.
