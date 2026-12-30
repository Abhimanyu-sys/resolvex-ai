# ResolveX AI deployment guide

## Docker Compose (recommended reproducible deployment)

1. Install Docker Desktop and start it.
2. From the repository root, create `.env` with:

```dotenv
POSTGRES_PASSWORD=replace-with-a-long-random-password
JWT_SECRET_KEY=replace-with-at-least-64-random-hex-characters
```

Generate a secret with `python3 -c "import secrets; print(secrets.token_hex(32))"`.
3. Run `docker compose up --build`.
4. Open the frontend at `http://localhost:5173`, API docs at `http://localhost:8000/docs`, and health at `http://localhost:8000/health`.
5. Create the first admin using the backend CLI in a one-off container: `docker compose exec api python create_admin.py`.

The compose stack uses PostgreSQL, a persistent volume for uploaded files, and a persistent volume for the local SQLite LangGraph checkpoint file. The frontend is built into static assets and served by Nginx. Ollama is disabled in this container configuration because a local laptop Ollama daemon is not reachable from a remote hosted container by default. Deterministic investigation and policy guardrails remain active; hosted LLM inference must be configured separately before describing a remote deployment as using an LLM.

## Hosted deployment

Deploy the backend container to a container host with a managed PostgreSQL database and persistent storage for `/app/uploads` and `/app/data`. Set `DATABASE_URL`, `JWT_SECRET_KEY`, `CORS_ORIGINS`, `AUTO_CREATE_TABLES=false`, `OLLAMA_ENABLED=false`, and `LANGGRAPH_CHECKPOINT_BACKEND=postgres` when using PostgreSQL-backed LangGraph checkpoints. Run migrations before starting the service. Deploy `frontend/` as a static site with `VITE_API_BASE_URL` set to the public backend URL. Create an admin through a secure one-off command; do not publish credentials in the repository or Devpost.

A successful local Docker build is not a public deployment. Verify the public `/health`, login, upload, and full case workflow from a separate browser before describing the project as deployed.
