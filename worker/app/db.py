import httpx
from .config import settings

class DBError(RuntimeError): pass

def headers(token: str | None = None, admin: bool = False):
    key = settings.supabase_service_role_key if admin else settings.supabase_anon_key
    if not settings.supabase_url or not key:
        raise DBError("Supabase is not configured on this worker.")
    return {"apikey": key, "Authorization": f"Bearer {key if admin else token or key}", "Content-Type":"application/json", "Prefer":"return=representation"}

async def rest(method: str, table: str, *, token: str | None = None, admin: bool = False, params: dict | None = None, body=None, prefer: str | None = None):
    h = headers(token, admin)
    if prefer: h["Prefer"] = prefer
    async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
        r = await client.request(method, f"{settings.supabase_url.rstrip('/')}/rest/v1/{table}", headers=h, params=params, json=body)
        if r.status_code >= 400:
            # Do not leak database response bodies into client-visible errors.
            raise DBError(f"Database operation failed ({r.status_code}).")
        if not r.content: return []
        try: return r.json()
        except ValueError: return []

async def rpc(name: str, args: dict | None = None):
    h = headers(admin=True)
    async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
        r = await client.post(f"{settings.supabase_url.rstrip('/')}/rest/v1/rpc/{name}", headers=h, json=args or {})
        if r.status_code >= 400: raise DBError(f"Database RPC failed ({r.status_code}).")
        return r.json() if r.content else None

async def auth_user(token: str):
    if not settings.supabase_url or not settings.supabase_anon_key: raise DBError("Supabase auth is not configured.")
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(f"{settings.supabase_url.rstrip('/')}/auth/v1/user", headers={"apikey":settings.supabase_anon_key,"Authorization":f"Bearer {token}"})
        if r.status_code != 200: return None
        return r.json()
