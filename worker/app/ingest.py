import csv, io, json
from fastapi import UploadFile, HTTPException

MAX_BYTES=10*1024*1024
MAX_ROWS=5000

async def parse_dataset(file: UploadFile):
    raw=await file.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES: raise HTTPException(413,"Dataset exceeds 10 MB.")
    name=(file.filename or "dataset").lower()
    try: text=raw.decode("utf-8-sig")
    except UnicodeDecodeError: raise HTTPException(400,"Dataset must be UTF-8 encoded.") from None
    try:
        if name.endswith(".csv"):
            rows=list(csv.DictReader(io.StringIO(text))); fmt="csv"
        elif name.endswith(".jsonl") or name.endswith(".ndjson"):
            rows=[json.loads(line) for line in text.splitlines() if line.strip()]; fmt="jsonl"
        elif name.endswith(".json"):
            data=json.loads(text); rows=data if isinstance(data,list) else data.get("items",data.get("data",[])); fmt="json"
        else: raise HTTPException(415,"Upload CSV, JSON, or JSONL.")
    except (json.JSONDecodeError, csv.Error, AttributeError, TypeError):
        raise HTTPException(400,"Dataset format is invalid.") from None
    if not isinstance(rows,list) or not rows or len(rows)>MAX_ROWS: raise HTTPException(400,f"Dataset must contain 1–{MAX_ROWS} records.")
    clean=[]
    for i,row in enumerate(rows):
        if not isinstance(row,dict): raise HTTPException(400,f"Record {i+1} must be an object.")
        prompt=row.get("prompt") or row.get("input") or row.get("question")
        if not isinstance(prompt,str) or not prompt.strip(): raise HTTPException(400,f"Record {i+1} is missing a prompt/input/question.")
        clean.append({"external_id":str(row.get("id",i+1)),"prompt":prompt[:100000],"reference_answer":row.get("reference_answer") or row.get("reference") or row.get("expected_output"),"metadata":{k:v for k,v in row.items() if k not in {"prompt","input","question","reference_answer","reference","expected_output","id"}}})
    return fmt,clean
