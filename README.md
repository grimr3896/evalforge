# EvalForge

LLM evaluation, comparison, and human preference annotation platform.

## Architecture

- `web/`: React + Vite frontend.
- `worker/`: FastAPI job worker and provider adapters.
- `supabase/`: database migrations and storage policies.
- `n8n/`: automation workflow exports.

## Current status

Infrastructure has been provisioned separately. Configure secrets in the hosting provider; never commit API keys or service-role credentials. See `docs/DEPLOYMENT.md` before deploying.

## Development

The worker can be run locally with `cd worker && pip install -r requirements.txt && uvicorn app.main:app --reload`.
