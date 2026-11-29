# Deployment guide

## Frontend (Vercel)
- Project root: `web`
- Framework: Vite
- Build: `npm run build`
- Output: `dist`
- Environment variables: `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `VITE_API_URL`.

## Worker (Railway)
- Repository: `grimr3896/evalforge`
- Root directory: `worker`
- Dockerfile: `Dockerfile`
- Health check: `/health`
- Start command: `sh -c 'exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}'`.

Set provider keys and `SUPABASE_SERVICE_ROLE_KEY` in Railway Variables only. The service-role key is required by the background worker and must never be exposed to the browser.

## Supabase
- Project URL: `https://mdavbdhjgrobpolmnmdt.supabase.co`
- Apply the ordered SQL migrations in `supabase/migrations` to a fresh project.
- Current deployed project already has the migrations applied.
- RLS and analytics views use invoker permissions.

## Smoke tests
- `GET /health` checks process liveness.
- `GET /ready` reports Auth and worker persistence configuration.
- `GET /v1/providers` reports configured model providers.
- GitHub Actions runs backend import/metric tests and a Vite production build on each push.

## Operational cautions
- Verify provider model IDs and account entitlements before paid tests.
- GLiNER2 endpoint fallback is regex-based if hosted inference fails; it is not a guarantee of complete PII detection.
- Nemotron 3.5 Parse accepts a single PNG/JPEG page image; PDFs need page rendering first.
- Configure per-model input/output token prices before interpreting cost estimates.
- Add rate limiting, user quotas and audit/alerting before public launch.
