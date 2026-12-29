# ResolveX AI v20 — Repair and workflow integration

## Changes

- Fixed built-in policy fallback normalization. Database-backed policies use `policy_name` and `policy_content`; the prior fallback path expected `name` and `content`, causing investigation to raise `KeyError: 'name'` when no active company policy existed.
- Normalized both database policy rows and built-in policy dictionaries into one stable investigation schema.
- Updated the investigation retry test double to accept the agent's optional database and supplier-response arguments.
- Connected uploaded procurement documents to the actual LangGraph Intake Agent. The agent extracts candidate values and identity warnings from the latest uploaded document of each type and persists the result in its `AgentRun` trace.
- Supplier-name and PO-number mismatches now stop the workflow for manual review. Uploading a corrected replacement document supersedes the earlier document of the same type for intake validation; older uploads remain in the case audit record.
- Document candidates are not applied automatically to case quantities.
- Corrected resolution preparation to include case unit price and currency when calculating invoice exposure.
- Expanded supplier instruction-injection detection and regression tests.
- Updated Docker Compose to build the frontend and serve the production bundle using Nginx, rather than starting the Vite development server.
- Added frontend Dockerfile, Nginx configuration, API health check, and Alembic migration/schema-drift checks in GitHub Actions.

## Validation performed in the packaging environment

- Python compilation across application and test source: passed.
- Direct smoke checks: passed for document-driven intake, identity mismatch blocking, latest-document replacement, policy normalization, supplier injection detection, and deterministic USD 200.00 exposure.
- Docker Compose and GitHub Actions YAML parse: passed.
- ZIP integrity: must be checked after packaging.
- Full pytest suite: **not run in this packaging environment** because LangGraph is not installed here and package-index access is unavailable. Run the complete suite on the project owner's Mac using the documented virtual environment.
- Frontend source was not changed in this repair; the owner previously reported a successful production build for the candidate package. Rebuild after extraction as a release check.

## Remaining external work

- Complete the full backend pytest run in the target environment.
- Rebuild the frontend in the target environment.
- Configure a hosted AI provider if the public deployment must show live LLM inference; local Ollama is not reachable from a remote container by default.
- Provision a persistent managed database/storage and complete a public end-to-end deployment.
- Record the technical walkthrough and submit the repository, deployment, video, and architecture/setup summary.

This is a hackathon MVP candidate, not production-certified software. Supplier communication remains simulated, human approval is required, and no payments or ledger actions are implemented.
