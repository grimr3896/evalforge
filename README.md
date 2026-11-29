# EvalForge

![CI](https://github.com/grimr3896/evalforge/actions/workflows/ci.yml/badge.svg)

**Live application:** https://evalforge-five.vercel.app  
**Source code:** https://github.com/grimr3896/evalforge

EvalForge is a full-stack LLM evaluation workspace for comparing models on custom datasets, combining blind pairwise AI judging with human preference annotation and agreement analysis.

> **Project status:** Deployed application and automated CI are in place. A representative, independently measured benchmark has not yet been published. Screenshots and a walkthrough will be added after capturing the live application; no demo media or benchmark figures are fabricated here.

## Why I built it

Model comparisons are often reduced to informal impressions or a single automated judge. EvalForge brings model outputs, blind AI comparisons, human preference labels and judge-agreement measurement into one workflow. The goal is to make model evaluation more repeatable and to produce structured preference data that can support later alignment and reward-model experiments.

## What it does

1. Create an authenticated workspace.
2. Upload prompt datasets in CSV, JSON or JSONL.
3. Register multiple models and configure provider endpoints.
4. Run the same prompts against selected models and record outputs, latency, token usage and estimated cost when pricing is configured.
5. Compare responses using randomized, blind pairwise AI judging.
6. Annotate A/B preferences, including ties and neither-preferred outcomes.
7. Calculate Cohen's kappa between human labels and AI judge decisions.
8. Export workspace-scoped preference pairs as JSONL.

Additional utilities include PII redaction (hosted GLiNER2 integration with a local regex fallback) and image-page document parsing through NVIDIA Nemotron 3.5 Parse.

## Technology

- **Frontend:** React 19, Vite
- **Backend:** Python, FastAPI
- **Database and authentication:** Supabase, PostgreSQL, Row Level Security (RLS)
- **Automation:** n8n workflow exports
- **CI:** GitHub Actions
- **Deployment:** Vercel (frontend), Railway (API/worker)

## Provider compatibility

The worker includes provider adapters for MiniMax, GLM and configurable OpenAI-compatible chat-completions endpoints. The OpenAI-compatible adapter can be used with OpenAI models and other services that expose that API shape. Claude is **not** currently a native Anthropic API adapter; using Claude requires an OpenAI-compatible gateway or proxy. Configure provider model IDs, endpoint URLs, credentials and account access before running paid evaluations.

## Design decisions

- **Blind, randomized comparisons:** A/B presentation order is randomized to reduce position bias; the judge's randomized order is mapped back to the original response IDs.
- **Workspace isolation:** Supabase Row Level Security scopes user access to workspace data.
- **Server-side credentials:** Provider API keys belong in the worker's environment, never in browser code or model records.
- **Honest operational model:** A run created through the API starts request-triggered in-process processing. The service can also poll persisted jobs when a Supabase service-role key is configured. Request-triggered tasks are not a durable queue guarantee: a process restart can interrupt an active task. Configure and test the background worker path for workloads that require restart recovery.
- **Measured results, not invented claims:** Benchmark win rates, costs and Cohen's kappa depend on actual runs and human annotations. No results are reported until a reproducible benchmark has been completed.

## Benchmark results

No representative benchmark has been published yet. To produce meaningful results, run a fixed dataset across at least three models, record the dataset version and model IDs, annotate a documented sample of pairs, and report:

- Number of prompts and models
- Per-model win rate and average latency
- Estimated cost per 1,000 prompts (only when token pricing is configured)
- Human-versus-judge Cohen's kappa and the number of paired annotations
- A short analysis of disagreements and limitations

## CV project summary

**EvalForge — LLM Evaluation & Preference Annotation Platform**  
React 19, Vite, FastAPI, Supabase/PostgreSQL (RLS), n8n, GitHub Actions

- Built a full-stack workspace for dataset-driven LLM comparisons, capturing model responses, latency, token usage and configurable cost estimates.
- Implemented blind randomized pairwise AI judging and human A/B preference annotation, including tie and neither-preferred outcomes.
- Added Cohen's kappa analysis to measure agreement between human annotations and AI judge decisions, plus workspace-scoped JSONL preference-pair export.
- Integrated provider adapters, Supabase authentication and Row Level Security, PII redaction utilities, document parsing, CI and deploy workflows.

## Repository layout

- `web/` — React + Vite frontend.
- `worker/` — FastAPI API and evaluation worker.
- `supabase/migrations/` — database schema, RLS policies and analytics views.
- `n8n/` — importable monitoring workflow exports.
- `.github/workflows/ci.yml` — worker tests and frontend build.

## Local development

### Worker

```bash
cd worker
python -m venv .venv
# Activate the virtual environment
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

Set `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY` and `VITE_API_URL` in the frontend environment. Configure provider credentials only in the trusted worker environment.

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

See [production setup and acceptance checks](docs/REMAINING_SETUP.md) for deployment configuration and the live validation steps.
