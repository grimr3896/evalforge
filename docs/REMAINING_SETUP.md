# Production setup and acceptance checklist

## Already provisioned
- Supabase database with workspace, dataset, model, run, annotation and job tables, RLS, private dataset storage and indexed job queries.
- Railway service `evalforge-worker`, linked to this repository and deployed from `worker/Dockerfile`.
- Vercel project `evalforge`, using the `web` root directory and Vite build.
- GitHub Actions CI for worker tests and frontend build.
- Importable n8n health and run-monitor workflow JSON.

## Required Railway variables
- `SUPABASE_URL=https://mdavbdhjgrobpolmnmdt.supabase.co`
- `SUPABASE_ANON_KEY` — publishable key (already configured).
- `SUPABASE_SERVICE_ROLE_KEY` — server-only secret. This is the one remaining infrastructure secret needed to let the worker claim durable queued jobs and persist results.
- `MINIMAX_API_KEY` and `GLM_API_KEY` (already configured).
- `NVIDIA_GLINER2_PII_API_KEY` and `NVIDIA_NEMOTRON_PARSE_API_KEY` (already configured).
- `ALLOWED_ORIGINS=https://evalforge-five.vercel.app`.

Never put the service-role key in Vercel, GitHub, browser code or n8n exports.

## Required Vercel variables
- `VITE_SUPABASE_URL=https://mdavbdhjgrobpolmnmdt.supabase.co`
- `VITE_SUPABASE_ANON_KEY` — publishable key (already configured).
- `VITE_API_URL=https://evalforge-worker-production.up.railway.app`

## Model integrations
- MiniMax defaults to `MiniMax-M3.1-Flash` using the OpenAI-compatible chat completions route.
- GLM defaults to `glm-5.3-flash`.
- Custom OpenAI-compatible providers can use per-model `base_url` and `api_key_env`.
- GLiNER2 PII calls the NVIDIA endpoint `https://integrate.api.nvidia.com/v1/chat/completions`; it extracts spans and the worker masks those spans. A local email/phone regex fallback is used if the hosted request fails.
- Nemotron 3.5 Parse calls `https://ai.api.nvidia.com/v1/retrieval/nvidia/nemotron-3.5-parse/parse`. The hosted endpoint accepts a single PNG/JPEG page image; PDF pages must be rendered to images first.

Provider IDs, API key types, model access and quotas must be checked against the actual provider account before production evaluation.

## Implemented
- Supabase email/password authentication and workspace management.
- CSV, JSON and JSONL dataset ingestion (10 MB and 5,000 row limits).
- Model registry with server-side provider credentials.
- Queued evaluation records with request-triggered processing, job claim and stale-lease recovery.
- Model response persistence, latency, token usage and optional per-model cost estimation.
- Blind randomized AI pairwise judge decisions and numeric scores.
- Automatic human annotation task creation, side-by-side review and preference capture.
- Cohen's kappa for matched categorical human/AI labels.
- Workspace-scoped JSONL preference export.
- Analytics views with invoker RLS and corrected aggregate calculations.
- n8n monitoring workflow exports and GitHub Actions CI.

## Final acceptance checks
1. Add `SUPABASE_SERVICE_ROLE_KEY` in Railway Variables, then redeploy.
2. Register a user in the deployed app and confirm email if Supabase requires it.
3. Create a workspace, upload a small dataset, register two models and queue a one- or two-row evaluation.
4. Confirm the worker completes the run and creates annotation tasks.
5. Submit one human preference and verify the JSONL export and Cohen's kappa endpoint.
6. Set per-model input/output USD per-million token rates before relying on cost reporting.
7. Add operational rate limits, audit events, usage quotas and alert delivery before public launch.
