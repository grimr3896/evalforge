# EvalForge

EvalForge is an LLM evaluation workspace for dataset-driven model comparison, AI judging and human preference annotation.

## Repository layout

- `web/` — React 19 + Vite frontend.
- `worker/` — FastAPI API and evaluation worker.
- `supabase/migrations/` — database schema, RLS and worker/analytics hardening.
- `n8n/` — importable monitoring workflow exports.
- `.github/workflows/ci.yml` — worker tests and frontend build.

## Core workflow

1. Sign in and create a workspace.
2. Upload a CSV, JSON or JSONL prompt dataset.
3. Register at least two models.
4. Queue an evaluation run.
5. The worker calls each model, stores responses, latency and token counts, then runs a blind pairwise AI judge.
6. Human annotation tasks are created for each case with model outputs.
7. Review A/B preferences, calculate human/AI Cohen's kappa and export preference pairs as JSONL.

## Local development

### Worker

```bash
cd worker
python -m venv .venv
# activate the environment
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd web
npm install
npm run dev
```

Set `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY` and `VITE_API_URL` in the frontend environment.

## Server-side secrets

Set provider keys and `SUPABASE_SERVICE_ROLE_KEY` only in Railway Variables or another trusted server environment. Never commit these secrets or expose the service-role key to the browser. The worker requires the service-role key to claim durable background jobs.

## Supported provider defaults

- MiniMax: `MiniMax-M3.1-Flash`
- GLM: `glm-5.3-flash`
- Custom OpenAI-compatible endpoints: configure a per-model base URL and an environment variable name for its key.

Provider model IDs and account entitlements should be verified before paid production runs.

## API overview

- `GET /health`, `GET /ready`
- `GET/POST /v1/workspaces`
- `GET/POST /v1/datasets`
- `GET/POST /v1/models`
- `POST /v1/runs`, `GET /v1/runs`, `GET /v1/runs/{id}`
- `GET /v1/annotations/next`, `POST /v1/annotations`
- `GET /v1/analytics/kappa`
- `GET /v1/exports/preference-pairs.jsonl`
- `POST /v1/pii/redact`
- `POST /v1/parse/document`

See `docs/REMAINING_SETUP.md` for production configuration and acceptance checks.
