import httpx
from .config import settings
class DBError(RuntimeError): pass
def headers(token:str|None=None,admin:bool=False):
    key=settings.supabase_service_role_key if admin else settings.supabase_anon_key
    if not settings.supabase_url or not key: raise DBError("Supabase is not configured on this worker.")
    return {"apikey":key,"Authorization":f"Bearer {key if admin else token or key}","Content-Type":"application/json","Prefer":"return=representation"}
async def rest(method:str,table:str,*,token:str|None=None,admin:bool=False,params:dict|None=None,body=None):
    h=headers(token,admin)
    async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as c:
        r=await c.request(method,f"{settings.supabase_url.rstrip('/')}/rest/v1/{table}",headers=h,params=params,json=body)
    if r.status_code>=400: raise DBError(f"Database operation failed ({r.status_code}).")
    return r.json() if r.content else []
async def rpc(name:str,args:dict|None=None):
    h=headers(admin=True)
    async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as c:
        r=await c.post(f"{settings.supabase_url.rstrip('/')}/rest/v1/rpc/{name}",headers=h,json=args or {})
    if r.status_code>=400: raise DBError(f"Database RPC failed ({r.status_code}).")
    return r.json() if r.content else None
async def auth_user(token:str):
    if not settings.supabase_url or not settings.supabase_anon_key: raise DBError("Supabase auth is not configured.")
    async with httpx.AsyncClient(timeout=20) as c:
        r=await c.get(f"{settings.supabase_url.rstrip('/')}/auth/v1/user",headers={"apikey":settings.supabase_anon_key,"Authorization":f"Bearer {token}"})
    return r.json() if r.status_code==200 else None
