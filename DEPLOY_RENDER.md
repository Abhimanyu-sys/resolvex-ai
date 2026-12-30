# Update the existing ResolveX Render deployment

This is an upgraded release candidate. The earlier v22 deployment is live, but this package has not yet been deployed. Complete the local tests and confirm the existing database mapping before triggering a deploy.

This repository has already been deployed. **Do not choose New Blueprint Instance for this upgrade.** That can create duplicate services and a second database. Update the existing GitHub repository and let the already-connected Render services deploy the new commit.

## Existing service URLs

- API: https://resolvex-api-27cl.onrender.com
- Frontend: https://resolvex-frontend-11m3.onrender.com
- Health: https://resolvex-api-27cl.onrender.com/health

The `render.yaml` keeps the existing resource names and database reference, and sets the known live frontend/API origins. If your Render dashboard shows different URLs, use the dashboard's actual values in `CORS_ORIGINS` (backend) and `VITE_API_BASE_URL` (frontend).

## Required backend environment

Confirm these values on the existing `resolvex-api` service in Render:

- `DATABASE_URL`: the existing `resolvex-db` connection string (do not replace or recreate the database).
- `LLM_PROVIDER=gemini`
- `GEMINI_API_KEY`: set privately in the Render Environment page; never commit or share it.
- `GEMINI_MODEL=gemini-3.5-flash-lite`
- `LANGGRAPH_CHECKPOINT_BACKEND=postgres`
- `DEMO_MODE=true`
- `CORS_ORIGINS=https://resolvex-frontend-11m3.onrender.com`
- `AUTO_CREATE_TABLES=false`

The Postgres checkpointer creates its own tables on first use. The application database migrations continue to run from the container start command.

## Required frontend environment

On the existing `resolvex-frontend` static site, confirm the build-time variable:

- `VITE_API_BASE_URL=https://resolvex-api-27cl.onrender.com`

After changing frontend build environment variables, trigger a new frontend deploy because Vite embeds this value at build time.

## Deploy sequence

1. Commit and push the upgraded repository to the same branch connected to the existing Render services.
2. Let the existing backend service deploy. Do not create a new Blueprint or database.
3. Confirm the backend deployment is Live and `/health` returns `status: ok`.
4. Confirm `LANGGRAPH_CHECKPOINT_BACKEND=postgres` is present on the backend.
5. Trigger the existing frontend static-site deploy if needed and verify login and the demo button.
6. Run one complete synthetic case and inspect the agent trace.
7. Run a second case with the injection phrase and confirm `ESCALATE_SECURITY_REVIEW`.
8. Restart/redeploy only after successful workflow verification, then verify a prior checkpoint can be read or resumed. Do not test this by deleting or modifying production data.

## Render Free limitations

- Free web services spin down after 15 minutes without inbound traffic and take about a minute to start again.
- Free web services have ephemeral filesystems; uploaded files in `/tmp` can be lost after restart, redeploy or spin-down.
- This deployment uses PostgreSQL for LangGraph checkpoint records rather than local `/tmp` files.
- Free Render Postgres is limited to 1 GB, expires 30 days after creation, and does not include backups. Export any data you need before expiry.
- Use synthetic data only. Supplier messages are simulated; no supplier email, ERP write, payment or ledger posting is executed.

For judges, open the frontend before recording so the service is awake. If using an uptime monitor during the judging window, a five-minute interval can keep the free backend warm, but monitor usage and Render instance-hour limits.
