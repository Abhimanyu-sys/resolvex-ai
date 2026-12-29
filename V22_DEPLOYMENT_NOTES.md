# v22 hosted inference and deployment additions

- Added optional Gemini REST inference provider while retaining Ollama local inference.
- Gemini responses are validated by the same strict Pydantic assessment schema.
- Added `LLM_PROVIDER` source reporting; unavailable providers use deterministic fallback.
- Normalized Render/Postgres connection URLs to SQLAlchemy psycopg 3 driver syntax.
- Made upload storage configurable via `UPLOAD_ROOT`.
- Added `render.yaml` for Render API, static frontend, and PostgreSQL.
- Added `DEPLOY_RENDER.md` with deployment, acceptance, and free-tier caveats.

This package is not claimed to be publicly deployed. Gemini credentials/model access must be provided by the user, and remote deployment must be independently verified.
