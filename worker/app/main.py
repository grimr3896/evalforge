import asyncio, csv, io, json, logging, re, secrets, os
from datetime import datetime, timezone
from contextlib import asynccontextmanager
from uuid import uuid4
from fastapi import FastAPI, HTTPException, Header, Depends, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from .config import settings
from .schemas import GenerateRequest, JudgeRequest
from .providers import generate, ProviderError
from .db import rest, rpc, auth_user, DBError
from .ingest import parse_dataset
from .metrics import cohens_kappa

logging.basicConfig(level=settings.log_level)
logger=logging.getLogger("evalforge")

async def worker_loop():
    while True:
        if not settings.supabase_service_role_key:
            await asyncio.sleep(10); continue
        try:
            claimed=await rpc("claim_next_evaluation_job",{"p_worker_name":"evalforge-worker"})
            if claimed:
                job=claimed[0] if isinstance(claimed,list) else claimed
                await process_run(job)
            else: await asyncio.sleep(3)
        except Exception: logger.exception("Worker poll failed"); await asyncio.sleep(10)

@asynccontextmanager
async def lifespan(app:FastAPI):
    task=asyncio.create_task(worker_loop())
    yield
    task.cancel()
    try: await task
    except asyncio.CancelledError: pass

app=FastAPI(title="EvalForge API",version="0.2.0",lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=[x.strip() for x in settings.allowed_origins.split(",") if x.strip()],allow_credentials=False,allow_methods=["GET","POST","PATCH","DELETE","OPTIONS"],allow_headers=["Authorization","Content-Type"])

async def current_user(authorization:str|None=Header(default=None)):
    if not authorization or not authorization.lower().startswith("bearer "): raise HTTPException(401,"Sign in to continue.")
    token=authorization.split(" ",1)[1]; user=await auth_user(token)
    if not user or not user.get("id"): raise HTTPException(401,"Session is invalid or expired.")
    return {"id":user["id"],"email":user.get("email"),"token":token}

def db_error(exc): raise HTTPException(503,str(exc)) from None

@app.get("/health")
async def health(): return {"status":"ok","service":"evalforge-worker","version":"0.2.0"}

@app.get("/ready")
async def ready():
    checks={"supabase_auth":bool(settings.supabase_url and settings.supabase_anon_key),"user_scoped_execution":True,"background_service_role":bool(settings.supabase_service_role_key),"minimax":bool(settings.minimax_api_key),"glm":bool(settings.glm_api_key),"custom_provider":bool(settings.model_api_key and settings.model_api_base_url and settings.model_id)}
    return {"status":"ready" if checks["supabase_auth"] else "degraded","checks":checks}

@app.get("/v1/providers")
async def providers():
    return {"providers":[{"id":"minimax","configured":bool(settings.minimax_api_key),"model":settings.minimax_model},{"id":"glm","configured":bool(settings.glm_api_key),"model":settings.glm_model},{"id":"openai_compatible","configured":bool(settings.model_api_key),"model":settings.model_id}]}

@app.get("/v1/auth/me")
async def me(user=Depends(current_user)): return {"user":{"id":user["id"],"email":user["email"]}}

@app.get("/v1/workspaces")
async def list_workspaces(user=Depends(current_user)):
    try: return await rest("GET","workspaces",token=user["token"],params={"select":"id,name,slug,owner_id,created_at","order":"created_at.desc"})
    except DBError as e: db_error(e)

@app.post("/v1/workspaces")
async def create_workspace(body:dict,user=Depends(current_user)):
    name=str(body.get("name","")).strip()
    if not name or len(name)>80: raise HTTPException(400,"Workspace name must be 1–80 characters.")
    slug=re.sub(r"[^a-z0-9]+","-",name.lower()).strip("-")[:55]+"-"+uuid4().hex[:6]
    try: return (await rest("POST","workspaces",token=user["token"],body={"name":name,"slug":slug,"owner_id":user["id"]}))[0]
    except DBError as e: db_error(e)

@app.get("/v1/datasets")
async def list_datasets(workspace_id:str,user=Depends(current_user)):
    try: return await rest("GET","datasets",token=user["token"],params={"select":"*","workspace_id":f"eq.{workspace_id}","order":"created_at.desc"})
    except DBError as e: db_error(e)

@app.post("/v1/datasets")
async def upload_dataset(workspace_id:str=Form(...),name:str=Form(...),file:UploadFile=File(...),user=Depends(current_user)):
    fmt,items=await parse_dataset(file)
    try:
        ds=(await rest("POST","datasets",token=user["token"],body={"workspace_id":workspace_id,"name":name[:120],"source_format":fmt,"item_count":len(items),"created_by":user["id"]}))[0]
        try: await rest("POST","dataset_items",token=user["token"],body=[{"dataset_id":ds["id"],**item} for item in items])
        except Exception:
            await rest("DELETE","datasets",token=user["token"],params={"id":f"eq.{ds['id']}"})
            raise
        return {"dataset":ds,"items_imported":len(items)}
    except DBError as e: db_error(e)

@app.get("/v1/datasets/{dataset_id}/items")
async def dataset_items(dataset_id:str,user=Depends(current_user)):
    try: return await rest("GET","dataset_items",token=user["token"],params={"select":"*","dataset_id":f"eq.{dataset_id}","order":"created_at.asc","limit":"5000"})
    except DBError as e: db_error(e)

@app.get("/v1/models")
async def list_models(workspace_id:str,user=Depends(current_user)):
    try: return await rest("GET","model_configs",token=user["token"],params={"select":"id,workspace_id,display_name,provider,model_id,base_url,api_key_env,parameters,is_enabled,input_usd_per_million,output_usd_per_million","workspace_id":f"eq.{workspace_id}","order":"created_at.desc"})
    except DBError as e: db_error(e)

@app.post("/v1/models")
async def add_model(body:dict,user=Depends(current_user)):
    if any(not body.get(k) for k in ("workspace_id","display_name","provider","model_id")): raise HTTPException(400,"workspace_id, display_name, provider and model_id are required.")
    if body.get("api_key") or body.get("key"): raise HTTPException(400,"Never store provider API keys in model records. Configure them as worker environment variables.")
    fields=("workspace_id","display_name","provider","model_id","base_url","api_key_env","parameters","is_enabled","input_usd_per_million","output_usd_per_million")
    payload={k:body[k] for k in fields if k in body}; payload["created_by"]=user["id"]
    try: return (await rest("POST","model_configs",token=user["token"],body=payload))[0]
    except DBError as e: db_error(e)

@app.post("/v1/runs")
async def create_run(body:dict,user=Depends(current_user)):
    workspace_id=body.get("workspace_id"); dataset_id=body.get("dataset_id"); model_ids=body.get("model_config_ids") or []
    if not workspace_id or not model_ids: raise HTTPException(400,"workspace_id and at least one model_config_id are required.")
    try:
        if dataset_id:
            ds=await rest("GET","datasets",token=user["token"],params={"select":"id,workspace_id","id":f"eq.{dataset_id}","limit":"1"})
            if not ds or ds[0]["workspace_id"]!=workspace_id: raise HTTPException(404,"Dataset not found in this workspace.")
            items=await rest("GET","dataset_items",token=user["token"],params={"select":"id,prompt,reference_answer","dataset_id":f"eq.{dataset_id}","order":"created_at.asc","limit":"5000"})
        else:
            raw=body.get("items") or []
            if not raw: raise HTTPException(400,"Choose a dataset or supply prompt items.")
            items=[{"id":None,"prompt":x.get("prompt") or x.get("input"),"reference_answer":x.get("reference_answer")} for x in raw]
        models=await rest("GET","model_configs",token=user["token"],params={"select":"id,workspace_id","id":f"in.({','.join(model_ids)})","is_enabled":"eq.true"})
        if len(models)!=len(set(model_ids)) or any(m["workspace_id"]!=workspace_id for m in models): raise HTTPException(400,"One or more models are unavailable in this workspace.")
        run=(await rest("POST","evaluation_runs",token=user["token"],body={"workspace_id":workspace_id,"dataset_id":dataset_id,"name":str(body.get("name") or "Evaluation run")[:120],"status":"queued","total_cases":len(items),"created_by":user["id"],"config":{"model_config_ids":model_ids,"judge":bool(body.get("judge",True)),"judge_provider":body.get("judge_provider","minimax")}}))[0]
        cases=[{"run_id":run["id"],"dataset_item_id":x.get("id"),"prompt":x["prompt"],"reference_answer":x.get("reference_answer"),"case_index":i} for i,x in enumerate(items) if x.get("prompt")]
        await rest("POST","evaluation_cases",token=user["token"],body=cases)
        await rest("POST","evaluation_run_models",token=user["token"],body=[{"run_id":run["id"],"model_config_id":mid} for mid in model_ids])
        jobs=await rest("POST","evaluation_jobs",token=user["token"],body={"run_id":run["id"],"requested_by":user["id"]})
        if jobs: asyncio.create_task(process_run(jobs[0],user["token"]))
        return {"run":run,"queued_cases":len(cases),"models":len(model_ids),"execution":"started"}
    except DBError as e: db_error(e)

@app.get("/v1/runs")
async def list_runs(workspace_id:str,user=Depends(current_user)):
    try: return await rest("GET","v_run_summary",token=user["token"],params={"select":"*","workspace_id":f"eq.{workspace_id}","order":"created_at.desc","limit":"100"})
    except DBError as e: db_error(e)

@app.get("/v1/runs/{run_id}")
async def run_detail(run_id:str,user=Depends(current_user)):
    try:
        runs=await rest("GET","evaluation_runs",token=user["token"],params={"select":"*","id":f"eq.{run_id}","limit":"1"})
        if not runs: raise HTTPException(404,"Run not found.")
        cases=await rest("GET","evaluation_cases",token=user["token"],params={"select":"*","run_id":f"eq.{run_id}","order":"case_index.asc"})
        ids=[x["id"] for x in cases]
        responses=await rest("GET","model_responses",token=user["token"],params={"select":"*,model_configs(display_name,provider,model_id)","evaluation_case_id":f"in.({','.join(ids)})"}) if ids else []
        scores=await rest("GET","judge_scores",token=user["token"],params={"select":"*","response_id":f"in.({','.join(x['id'] for x in responses)})"}) if responses else []
        decisions=await rest("GET","pairwise_judge_decisions",token=user["token"],params={"select":"*","evaluation_case_id":f"in.({','.join(ids)})"}) if ids else []
        return {"run":runs[0],"cases":cases,"responses":responses,"judge_scores":scores,"pairwise_decisions":decisions}
    except DBError as e: db_error(e)

@app.post("/v1/annotations")
async def annotate(body:dict,user=Depends(current_user)):
    if any(not body.get(k) for k in ("annotation_task_id","response_a_id","response_b_id","winner")) or body["winner"] not in {"a","b","tie","neither"}: raise HTTPException(400,"Provide task, both response IDs, and winner (a/b/tie/neither).")
    try:
        tasks=await rest("GET","annotation_tasks",token=user["token"],params={"select":"id,evaluation_case_id","id":f"eq.{body['annotation_task_id']}","limit":"1"})
        if not tasks: raise HTTPException(404,"Annotation task not found.")
        task_case=tasks[0]["evaluation_case_id"]
        valid_responses=await rest("GET","model_responses",token=user["token"],params={"select":"id","id":f"in.({body['response_a_id']},{body['response_b_id']})","evaluation_case_id":f"eq.{task_case}"})
        if len(valid_responses)!=2: raise HTTPException(400,"Both selected responses must belong to this annotation task.")
        randomized=bool(body.get("randomized_order",False)); winner=body["winner"]
        response_a_id=body["response_a_id"]; response_b_id=body["response_b_id"]
        if body.get("display_order_randomized") and randomized:
            response_a_id,response_b_id=response_b_id,response_a_id
            winner={"a":"b","b":"a","tie":"tie","neither":"neither"}[winner]
        row={"annotation_task_id":body["annotation_task_id"],"response_a_id":response_a_id,"response_b_id":response_b_id,"winner":winner,"rationale":str(body.get("rationale",""))[:5000],"annotator_id":user["id"],"randomized_order":randomized}
        saved=await rest("POST","preference_pairs",token=user["token"],body=row)
        await rest("PATCH","annotation_tasks",token=user["token"],params={"id":f"eq.{body['annotation_task_id']}"},body={"status":"completed","completed_at":datetime.now(timezone.utc).isoformat()})
        return saved[0]
    except DBError as e: db_error(e)

@app.get("/v1/annotations/next")
async def next_annotation(workspace_id:str,user=Depends(current_user)):
    try:
        tasks=await rest("GET","annotation_tasks",token=user["token"],params={"select":"id,evaluation_case_id,status","workspace_id":f"eq.{workspace_id}","status":"in.(pending,in_progress)","order":"created_at.asc","limit":"50"})
        for task in tasks:
            case=await rest("GET","evaluation_cases",token=user["token"],params={"select":"id,prompt,reference_answer","id":f"eq.{task['evaluation_case_id']}","limit":"1"})
            responses=await rest("GET","model_responses",token=user["token"],params={"select":"id,response_text,model_config_id,model_configs(display_name)","evaluation_case_id":f"eq.{task['evaluation_case_id']}","status":"eq.success","order":"model_config_id.asc"})
            if case and len(responses)>=2:
                swap=bool(secrets.randbits(1)); ordered=responses[:2]
                if swap: ordered.reverse()
                return {"task":task,"case":case[0],"response_left":ordered[0],"response_right":ordered[1],"randomized":swap}
        return None
    except DBError as e: db_error(e)

@app.get("/v1/analytics/kappa")
async def kappa(workspace_id:str,user=Depends(current_user)):
    try:
        tasks=await rest("GET","annotation_tasks",token=user["token"],params={"select":"id,evaluation_case_id","workspace_id":f"eq.{workspace_id}","limit":"5000"})
        task_ids=[t["id"] for t in tasks]
        pairs=await rest("GET","preference_pairs",token=user["token"],params={"select":"annotation_task_id,winner","annotation_task_id":f"in.({','.join(task_ids)})","order":"created_at.asc","limit":"5000"}) if task_ids else []
        decisions=await rest("GET","pairwise_judge_decisions",token=user["token"],params={"select":"evaluation_case_id,winner","workspace_id":f"eq.{workspace_id}","limit":"5000"})
        task_case={t["id"]:t["evaluation_case_id"] for t in tasks}; ai={d["evaluation_case_id"]:d["winner"] for d in decisions}
        human=[]; judge=[]
        for p in pairs:
            cid=task_case.get(p["annotation_task_id"])
            if cid in ai: human.append(p["winner"]); judge.append(ai[cid])
        return {"n":len(human),"cohens_kappa":cohens_kappa(human,judge)}
    except DBError as e: db_error(e)

@app.get("/v1/exports/preference-pairs.jsonl")
async def export_pairs(workspace_id:str,user=Depends(current_user)):
    try:
        tasks=await rest("GET","annotation_tasks",token=user["token"],params={"select":"id","workspace_id":f"eq.{workspace_id}","limit":"10000"})
        task_ids=[t["id"] for t in tasks]
        pairs=await rest("GET","preference_pairs",token=user["token"],params={"select":"*","annotation_task_id":f"in.({','.join(task_ids)})","order":"created_at.asc","limit":"10000"}) if task_ids else []
        body="".join(json.dumps(x,ensure_ascii=False)+"\n" for x in pairs)
        return StreamingResponse(iter([body]),media_type="application/x-ndjson",headers={"Content-Disposition":"attachment; filename=evalforge-preference-pairs.jsonl"})
    except DBError as e: db_error(e)

@app.post("/v1/generate")
async def generate_endpoint(body:GenerateRequest,user=Depends(current_user)):
    try: return {"ok":True,"result":await generate(body.provider,body.model,[m.model_dump() for m in body.messages],body.temperature,body.max_tokens)}
    except ProviderError as e: raise HTTPException(502,str(e)) from None

@app.post("/v1/judge/pairwise")
async def pairwise_judge(body:JudgeRequest,user=Depends(current_user)):
    swapped=bool(secrets.randbits(1)); first,second=(body.response_b,body.response_a) if swapped else (body.response_a,body.response_b)
    prompt=f"{body.rubric}\nPrompt: {body.prompt}\nResponse X: {first}\nResponse Y: {second}\nReturn JSON with winner X/Y/tie/neither, rationale, scores X/Y from 1-5."
    try:
        result=await generate("minimax",None,[{"role":"system","content":"You are an impartial evaluator. Output JSON only."},{"role":"user","content":prompt}],0,800)
        d=json.loads(result["content"].strip().removeprefix("```json").removesuffix("```").strip()); w=d["winner"].lower()
        if w not in {"x","y","tie","neither"}: raise ValueError()
        return {"winner":{"x":"b" if swapped else "a","y":"a" if swapped else "b","tie":"tie","neither":"neither"}[w],"rationale":d.get("rationale",""),"scores":d.get("scores",{}),"blind_order_swapped":swapped}
    except ProviderError as e: raise HTTPException(502,str(e)) from None
    except Exception: raise HTTPException(502,"Judge returned invalid JSON.") from None

@app.post("/v1/pii/redact")
async def redact_pii(body:dict,user=Depends(current_user)):
    text_in=str(body.get("text",""))
    if len(text_in)>16000: raise HTTPException(413,"Text is too large for the GLiNER endpoint (16,000 characters).")
    if settings.nvidia_gliner2_pii_api_key and settings.nvidia_gliner2_pii_base_url:
        try:
            labels=["person","full_name","first_name","middle_name","last_name","date_of_birth","email","phone_number","address","street_address","city","state_or_region","postal_code","country","government_id","national_id_number","passport_number","drivers_license_number","license_number","tax_id","tax_number","bank_account","account_number","routing_number","iban","payment_card","card_number","card_expiry","card_cvv","username","ip_address","account_id","sensitive_account_id","password","secret","api_key","access_token","recovery_code","sensitive_date","document_date","expiration_date","transaction_date"]
            import httpx
            async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
                response=await client.post(settings.nvidia_gliner2_pii_base_url,headers={"Authorization":f"Bearer {settings.nvidia_gliner2_pii_api_key}","Content-Type":"application/json"},json={"model":"fastino/gliner2-pii","messages":[{"role":"user","content":text_in}],"labels":labels,"threshold":0.35,"flat_ner":False})
                response.raise_for_status()
            content=response.json()["choices"][0]["message"]["content"]
            extraction=json.loads(content) if isinstance(content,str) else content
            spans=extraction.get("entities",extraction.get("spans",[])) if isinstance(extraction,dict) else []
            clean=text_in
            valid=[]
            for span in spans:
                start,end=int(span.get("start",-1)),int(span.get("end",-1))
                if 0<=start<end<=len(text_in): valid.append((start,end,str(span.get("label","PII")).upper()))
            for start,end,label in sorted(valid,reverse=True):
                clean=clean[:start]+f"[{label}]"+clean[end:]
            return {"redacted_text":clean,"method":"gliner2-pii","entities_redacted":len(valid)}
        except Exception:
            logger.warning("GLiNER PII request failed; using local fallback.")
    clean=re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}","[EMAIL]",text_in)
    clean=re.sub(r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)","[PHONE]",clean)
    return {"redacted_text":clean,"method":"local-regex-fallback","entities_redacted":int(clean!=text_in)}

@app.post("/v1/parse/document")
async def parse_document(file:UploadFile=File(...),user=Depends(current_user)):
    if not settings.nvidia_nemotron_parse_api_key or not settings.nvidia_nemotron_parse_base_url: raise HTTPException(503,"Nemotron Parse is not configured.")
    if file.content_type not in {"image/png","image/jpeg","image/jpg"}: raise HTTPException(415,"Nemotron 3.5 Parse endpoint accepts one PNG or JPEG page image. Render PDF pages to images first.")
    raw=await file.read(10*1024*1024+1)
    if len(raw)>10*1024*1024: raise HTTPException(413,"Image exceeds 10 MB.")
    import httpx
    async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
        r=await client.post(settings.nvidia_nemotron_parse_base_url,headers={"Authorization":f"Bearer {settings.nvidia_nemotron_parse_api_key}","Accept":"application/json"},files={"document":(file.filename or "page.jpg",raw,file.content_type)})
        if r.status_code>=400: raise HTTPException(502,"Nemotron parsing request failed.")
        return r.json()

async def process_run(job:dict, token:str|None=None):
    run_id=job["run_id"]
    try:
        await rest("PATCH","evaluation_jobs",token=token,admin=token is None,params={"id":f"eq.{job['id']}"},body={"status":"processing","claimed_at":datetime.now(timezone.utc).isoformat(),"attempts":int(job.get("attempts") or 0)+1})
        runs=await rest("GET","evaluation_runs",token=token,admin=token is None,params={"select":"*","id":f"eq.{run_id}","limit":"1"})
        if not runs: raise RuntimeError("Evaluation run missing.")
        run=runs[0]; cfg=run.get("config") or {}; mids=cfg.get("model_config_ids",[])
        models=await rest("GET","model_configs",token=token,admin=token is None,params={"select":"*","id":f"in.({','.join(mids)})","is_enabled":"eq.true","order":"id.asc"})
        cases=await rest("GET","evaluation_cases",token=token,admin=token is None,params={"select":"*","run_id":f"eq.{run_id}","order":"case_index.asc"})
        await rest("PATCH","evaluation_runs",token=token,admin=token is None,params={"id":f"eq.{run_id}"},body={"status":"running","started_at":datetime.now(timezone.utc).isoformat()})
        done=0
        for case in cases:
            responses=[]
            for model in models:
                try:
                    p=(model.get("provider") or "").lower()
                    result=await generate(p,model.get("model_id"),[{"role":"user","content":case["prompt"]}],float((model.get("parameters") or {}).get("temperature",0.2)),int((model.get("parameters") or {}).get("max_tokens",1024)),base_url=model.get("base_url"),api_key=os.getenv(model.get("api_key_env") or "") or None)
                    cost=None
                    if result.get("prompt_tokens") is not None and model.get("input_usd_per_million") is not None and model.get("output_usd_per_million") is not None:
                        cost=(result["prompt_tokens"]*float(model["input_usd_per_million"])+int(result.get("completion_tokens") or 0)*float(model["output_usd_per_million"]))/1_000_000
                    row={"evaluation_case_id":case["id"],"model_config_id":model["id"],"response_text":result["content"],"status":"success","latency_ms":result["latency_ms"],"input_tokens":result.get("prompt_tokens"),"output_tokens":result.get("completion_tokens"),"estimated_cost_usd":cost,"provider_request_id":result.get("provider_request_id")}
                except Exception as e:
                    logger.warning("Provider failure for run %s: %s",run_id,type(e).__name__)
                    row={"evaluation_case_id":case["id"],"model_config_id":model["id"],"status":"error","error_message":"Provider call failed."}
                responses.extend(await rest("POST","model_responses",token=token,admin=token is None,body=row))
            good=[r for r in responses if r.get("status")=="success" and r.get("response_text")]
            if cfg.get("judge") and len(good)>=2:
                a,b=good[:2]; swap=bool(secrets.randbits(1)); x,y=(b,a) if swap else (a,b)
                prompt=f"Judge accuracy, helpfulness, relevance and safety. Prompt: {case['prompt']} Reference: {case.get('reference_answer') or 'Not provided'} Response X: {x['response_text']} Response Y: {y['response_text']}. Return JSON winner X/Y/tie/neither, rationale, scores X/Y 1-5."
                try:
                    j=await generate(cfg.get("judge_provider","minimax"),None,[{"role":"system","content":"You are impartial. Output valid JSON only."},{"role":"user","content":prompt}],0,800)
                    d=json.loads(j["content"].strip().removeprefix("```json").removesuffix("```").strip()); w=d["winner"].lower()
                    if w not in {"x","y","tie","neither"}: raise ValueError()
                    winner={"x":"b" if swap else "a","y":"a" if swap else "b","tie":"tie","neither":"neither"}[w]
                    await rest("POST","pairwise_judge_decisions",token=token,admin=token is None,body={"workspace_id":run["workspace_id"],"evaluation_case_id":case["id"],"response_a_id":a["id"],"response_b_id":b["id"],"judge_model":j["model"],"winner":winner,"rationale":str(d.get("rationale",""))[:5000],"scores":d.get("scores",{})})
                    raw_scores=d.get("scores") or {}
                    score_x=raw_scores.get("X",raw_scores.get("x")); score_y=raw_scores.get("Y",raw_scores.get("y"))
                    score_a,score_b=(score_y,score_x) if swap else (score_x,score_y)
                    score_rows=[]
                    for response_id,score in ((a["id"],score_a),(b["id"],score_b)):
                        try:
                            numeric=float(score)
                            if 1 <= numeric <= 5: score_rows.append({"response_id":response_id,"judge_model":j["model"],"overall_score":numeric,"labels":{"dimension":"pairwise_overall"}})
                        except (TypeError,ValueError): pass
                    if score_rows: await rest("POST","judge_scores",token=token,admin=token is None,body=score_rows)
                except Exception: logger.warning("Pairwise judge failed for case %s",case["id"])
            await rest("POST","annotation_tasks",token=token,admin=token is None,body={"workspace_id":run["workspace_id"],"evaluation_case_id":case["id"],"created_by":run["created_by"]})
            done+=1
            await rest("PATCH","evaluation_runs",token=token,admin=token is None,params={"id":f"eq.{run_id}"},body={"completed_cases":done})
        await rest("PATCH","evaluation_runs",token=token,admin=token is None,params={"id":f"eq.{run_id}"},body={"status":"completed","completed_at":datetime.now(timezone.utc).isoformat()})
        await rest("PATCH","evaluation_jobs",token=token,admin=token is None,params={"id":f"eq.{job['id']}"},body={"status":"completed","finished_at":datetime.now(timezone.utc).isoformat()})
    except Exception:
        logger.exception("Evaluation run %s failed",run_id)
        await rest("PATCH","evaluation_runs",token=token,admin=token is None,params={"id":f"eq.{run_id}"},body={"status":"failed","error_message":"Evaluation worker failed.","completed_at":datetime.now(timezone.utc).isoformat()})
        await rest("PATCH","evaluation_jobs",token=token,admin=token is None,params={"id":f"eq.{job['id']}"},body={"status":"failed","last_error":"Evaluation worker failed.","finished_at":datetime.now(timezone.utc).isoformat()})
