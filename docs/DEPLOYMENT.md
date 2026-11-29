# Deployment status and setup

## Services already provisioned
- Vercel frontend project: EvalForge.
- Supabase project: EvalForge.
- Railway service: evalforge-worker.

Provisioning a service is not the same as deploying application source. Connect this repository to the Railway service and configure its root directory as `worker` (or deploy with the Dockerfile in that directory). Set the start command to `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.

## Railway variables
Set secrets in Railway Variables, never in Git:
- `MINIMAX_API_KEY`
- `GLM_API_KEY`
- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY` (server only; never expose to browser)
- Optional `MODEL_API_BASE_URL`, `MODEL_API_KEY`, `MODEL_ID`
- Optional `NVIDIA_GLINER2_PII_API_KEY`, `NVIDIA_NEMOTRON_PARSE_API_KEY`

Also set `ALLOWED_ORIGINS` to the exact Vercel origin.

## Health checks
- `GET /health`: process liveness.
- `GET /ready`: provider/persistence configuration status.
- `GET /v1/providers`: configured provider list.

## API smoke test
```bash
curl https://YOUR-WORKER-DOMAIN/health
```

## Important current limitations
This first worker commit provides synchronous model calls and a blind pairwise judge endpoint. It does not yet implement dataset ingestion, durable evaluation jobs, Supabase writes, authentication, PII redaction, Nemotron parsing, usage-based cost accounting, or the complete web UI. Do not treat it as production-ready until those are implemented and tested. Verify the model IDs and provider API compatibility against the provider accounts before production use.
