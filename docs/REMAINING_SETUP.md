# EvalForge production setup and feature boundaries

## Connected infrastructure
- Supabase project with workspace, dataset, model, evaluation, annotation and job tables.
- Railway worker service connected to this GitHub repository.
- Vercel project has a production build sourced from the repository's `web` directory.
- GitHub Actions CI runs backend tests and frontend build.

## Required Railway variables
- `SUPABASE_URL=https://mdavbdhjgrobpolmnmdt.supabase.co`
- `SUPABASE_ANON_KEY` (publishable key; already configured)
- `SUPABASE_SERVICE_ROLE_KEY` (server-only secret; required for the durable worker queue)
- `MINIMAX_API_KEY`, `GLM_API_KEY` (already present in the Railway environment)
- `ALLOWED_ORIGINS=https://evalforge-five.vercel.app`

## Required Vercel variables
- `VITE_SUPABASE_URL`
- `VITE_SUPABASE_ANON_KEY`
- `VITE_API_URL=https://evalforge-worker-production.up.railway.app`

## Provider-specific caveats
- Verify provider model IDs and API URLs before running paid evaluations.
- GLiNER2 and Nemotron Parse API credentials do not identify the actual NIM endpoint URL. Set `NVIDIA_GLINER2_PII_BASE_URL` and `NVIDIA_NEMOTRON_PARSE_BASE_URL` from the NVIDIA NIM deployment you intend to use.
- The current PII endpoint uses a basic local email/phone regex fallback. It is not equivalent to GLiNER2 entity recognition.
- Costs are estimated only when per-million input and output token prices are set on each model record. Missing rates mean unknown cost, not zero.

## Implemented in this repository
- Supabase email/password authentication and workspace selection.
- CSV, JSON and JSONL dataset import (10 MB / 5,000 row caps).
- Model registry without browser-side API secrets.
- Evaluation run creation and durable job queue integration.
- Worker model invocation, response persistence, latency and token capture.
- Blind AI pairwise judge decisions.
- Automatic annotation-task creation and human preference capture.
- Cohen's kappa for matched human/AI labels.
- Preference-pair JSONL export.
- Dashboard UI, run detail, model and dataset management.
- n8n workflow exports and CI.

## Remaining production acceptance gates
1. Add the Supabase service-role/secret key to Railway Variables. It must never be exposed to Vercel or committed to Git.
2. Complete one authenticated test account, create a workspace, upload a dataset, register two models and run a small test.
3. Verify the chosen model IDs against the current provider account docs and quotas.
4. Configure the NVIDIA NIM endpoint URLs before enabling hosted GLiNER2 or Nemotron Parse.
5. Add operational rate limits, audit events, billing/usage controls and alerts before opening registration to the public.
