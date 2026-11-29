import time,httpx
from .config import settings
class ProviderError(RuntimeError): pass
def provider_config(name:str):
    key=name.lower().replace("-","_")
    if key=="minimax": return settings.minimax_base_url,settings.minimax_api_key,settings.minimax_model
    if key in {"glm","zhipu","zai"}: return settings.glm_base_url,settings.glm_api_key,settings.glm_model
    if key in {"openai","openai_compatible","custom","nvidia"}: return settings.model_api_base_url,settings.model_api_key,settings.model_id
    raise ProviderError(f"Unsupported provider: {name}")
async def generate(provider:str,model:str|None,messages:list[dict],temperature:float,max_tokens:int,base_url:str|None=None,api_key:str|None=None):
    default_base,default_key,default_model=provider_config(provider)
    base=base_url or default_base; key=api_key or default_key
    if not base or not key: raise ProviderError(f"Provider '{provider}' is not configured on the worker.")
    if not (model or default_model): raise ProviderError(f"No model ID configured for provider '{provider}'.")
    payload={"model":model or default_model,"messages":messages,"temperature":temperature,"max_tokens":max_tokens}
    start=time.perf_counter()
    async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
        try:
            r=await client.post(f"{base.rstrip('/')}/chat/completions",headers={"Authorization":f"Bearer {key}","Content-Type":"application/json"},json=payload); r.raise_for_status()
        except httpx.HTTPStatusError as e: raise ProviderError(f"Provider request failed with HTTP {e.response.status_code}.") from None
        except httpx.TimeoutException: raise ProviderError("Provider request timed out.") from None
        except httpx.HTTPError: raise ProviderError("Provider request could not be completed.") from None
    data=r.json(); choices=data.get("choices") or []
    if not choices: raise ProviderError("Provider returned no choices.")
    usage=data.get("usage") or {}
    return {"provider":provider,"model":payload["model"],"content":choices[0].get("message",{}).get("content",""),"latency_ms":round((time.perf_counter()-start)*1000),"prompt_tokens":usage.get("prompt_tokens"),"completion_tokens":usage.get("completion_tokens"),"total_tokens":usage.get("total_tokens"),"provider_request_id":data.get("id")}
