# Public demo deployment on Render

This Blueprint creates a Render API service, a static frontend, and a managed PostgreSQL database. It is intended for a short-lived hackathon demonstration, not production deployment.

## Before deploying

1. Push this repository to a GitHub repository you control.
2. Create a Gemini API key at https://aistudio.google.com/apikey.
3. Confirm the key has access to the model configured in `GEMINI_MODEL`. The default is `gemini-3.5-flash-lite`; model access and quotas depend on the Google AI Studio project. Never commit the key.

## Deploy

1. Open https://dashboard.render.com/blueprints.
2. Choose **New Blueprint Instance** and connect the GitHub repository containing `render.yaml`.
3. Review the resources: `resolvex-api`, `resolvex-frontend`, and `resolvex-db`.
4. When prompted for `GEMINI_API_KEY`, paste the key into Render's secret field. Do not paste it into chat, GitHub, or source files.
5. Approve deployment. Render will build the API Docker image, run Alembic migrations at container startup, build the Vite frontend, and create PostgreSQL.
6. Wait until both web services show **Live**.
7. Test `https://resolvex-api.onrender.com/health` and open `https://resolvex-frontend.onrender.com`.
8. Create an administrator using Render's shell/one-off execution if available on the selected plan. If shell access is unavailable, use a temporary local command against the same database only after securely configuring its connection string; never add an administrator password to the repository.

## Important free-plan limitations

- Render free web services spin down after 15 minutes without inbound traffic and can take about a minute to wake.
- Free web service filesystems are ephemeral. Uploaded original files and LangGraph SQLite checkpoints under `/tmp` can disappear on restart or spin-down. Extracted document text and application records are stored in PostgreSQL, but this does not make the original files or checkpoint file durable.
- Render free PostgreSQL databases expire 30 days after creation. This is suitable only for the short contest demo; export any data you need before expiry.
- For persistent uploads/checkpoints and always-on service, use paid compute with a persistent disk or move those components to durable managed storage.

## Demo acceptance checks

- `/health` returns `{"status":"ok", ...}`.
- Frontend login works against the public API.
- A new synthetic case can be created.
- Upload PO, GRN and invoice PDFs; verify extracted candidate fields and manual-review state.
- Run reconciliation and confirm deterministic quantities and exposure.
- The investigation event should show `ai_assessment_source: gemini` when the key/model are available. If Gemini is unavailable or quota-limited, the app must show deterministic fallback instead.
- Record a simulated supplier response, prepare a recommendation, and approve it as an authorized reviewer.
- Confirm no financial action is executed.

## Security and scope

Use synthetic data only. Public demo registrations are not a substitute for reviewer/admin setup. Never expose API keys or JWT secrets. The system is a contest prototype: it does not perform ERP writes, supplier email delivery, payment, or ledger posting. It is not certified for production procurement data.
