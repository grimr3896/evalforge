import json
import logging
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from .config import settings
from .schemas import GenerateRequest, JudgeRequest
from .providers import generate, ProviderError

logging.basicConfig(level=settings.log_level)
logger = logging.getLogger("evalforge")
app = FastAPI(title="EvalForge Worker", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=[x.strip() for x in settings.allowed_origins.split(",") if x.strip()], allow_credentials=False, allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"])

@app.get("/health")
async def health():
    return {"status": "ok", "service": "evalforge-worker"}

@app.get("/ready")
async def ready():
    configured = {
        "minimax": bool(settings.minimax_api_key and settings.minimax_base_url),
        "glm": bool(settings.glm_api_key and settings.glm_base_url),
        "openai_compatible": bool(settings.model_api_key and settings.model_api_base_url and settings.model_id),
        "supabase": bool(settings.supabase_url and settings.supabase_service_role_key),
    }
    return {"status": "ready" if any(configured.values()) else "degraded", "providers": configured, "persistence": configured["supabase"]}

@app.get("/v1/providers")
async def providers():
    return {"providers": [
        {"id": "minimax", "configured": bool(settings.minimax_api_key), "model": settings.minimax_model},
        {"id": "glm", "configured": bool(settings.glm_api_key), "model": settings.glm_model},
        {"id": "openai_compatible", "configured": bool(settings.model_api_key), "model": settings.model_id},
    ]}

@app.post("/v1/generate")
async def generate_endpoint(body: GenerateRequest):
    try:
        result = await generate(body.provider, body.model, [m.model_dump() for m in body.messages], body.temperature, body.max_tokens)
        return {"ok": True, "result": result}
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from None

@app.post("/v1/judge/pairwise")
async def pairwise_judge(body: JudgeRequest):
    # Blind A/B order is randomized; returned labels are mapped back to original A/B.
    import secrets
    swapped = bool(secrets.randbits(1))
    first, second = (body.response_b, body.response_a) if swapped else (body.response_a, body.response_b)
    prompt = f"""{body.rubric}

User prompt:
{body.prompt}

Response X:
{first}

Response Y:
{second}

Return ONLY valid JSON with keys winner (X, Y, or tie), rationale (string), and scores (object with X and Y numeric scores from 1 to 5)."""
    try:
        result = await generate("minimax", None, [{"role":"system","content":"You are a rigorous, impartial evaluator. Do not infer identities."},{"role":"user","content":prompt}], 0, 800)
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from None
    try:
        raw = result["content"].strip().removeprefix("```json").removesuffix("```").strip()
        decision = json.loads(raw)
        winner = decision.get("winner")
        if winner not in {"X", "Y", "tie"}:
            raise ValueError()
        mapped = {"X": "B" if swapped else "A", "Y": "A" if swapped else "B", "tie": "tie"}[winner]
        return {"ok": True, "winner": mapped, "rationale": decision.get("rationale", ""), "scores": decision.get("scores", {}), "blind_order_swapped": swapped, "usage": {k: result.get(k) for k in ("latency_ms","prompt_tokens","completion_tokens","total_tokens")}}
    except (ValueError, TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=502, detail="Judge returned an invalid decision format.") from None
