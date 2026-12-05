#!/usr/bin/env python3
"""Additive JSONL instrumentation events for consumer measurement pipelines."""
import json,re,uuid
from datetime import datetime, timezone
from pathlib import Path

SCHEMA="mumei-audit-consumer-pilot.instrumentation-event/v0"
KEYS={"schema","event_id","span","occurred_at","captured_at","capture_quality","row_key","batch_id","artifact_references","outcome","friction","boundary"}
REF_KEYS={"path","sha256","byte_count"}
SPANS={"freeze/pre-registration","generation/batching intake","model invocation","candidate persistence","verification/measurement","vacuity/retention/sidecar packaging","report composition","consumer re-check","supersession/correction"}
QUALITIES={"direct_capture","backfilled","imprecise","missing_evidence"}
SECRET=re.compile(r"(?i)(api[_-]?key|secret|token|password|authorization|bearer\s+[a-z0-9._-]+)")
BOUNDARY="instrumentation process evidence only; never correctness, adequacy, approval, measurement quality, semantic equivalence, generation quality, defect absence, productivity, or outcome-quality evidence"

def utcnow(): return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def sha(v): return isinstance(v,str) and len(v)==64 and all(c in "0123456789abcdef" for c in v)
def rfc3339(v): return isinstance(v,str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z",v or "") is not None

def validate_event(obj):
 problems=[]
 if not isinstance(obj,dict): return ["event: object required"]
 if set(obj)!=KEYS: problems.append("event: exact keys violation"); return problems
 if obj["schema"]!=SCHEMA: problems.append("schema mismatch")
 if not isinstance(obj["event_id"],str) or not obj["event_id"]: problems.append("event_id required")
 if obj["span"] not in SPANS: problems.append("unknown span")
 if not rfc3339(obj["occurred_at"]): problems.append("occurred_at malformed")
 if not rfc3339(obj["captured_at"]): problems.append("captured_at malformed")
 if obj["capture_quality"] not in QUALITIES: problems.append("unknown capture_quality")
 for k in ("row_key","batch_id"):
  if obj[k] is not None and (not isinstance(obj[k],str) or not obj[k]): problems.append(f"{k} malformed")
 if not isinstance(obj["artifact_references"],list): problems.append("artifact_references list required")
 else:
  for i,r in enumerate(obj["artifact_references"]):
   if not isinstance(r,dict) or set(r)!=REF_KEYS: problems.append(f"artifact_references[{i}]: exact keys violation"); continue
   if not isinstance(r["path"],str) or not r["path"] or r["path"].startswith("/") or ".." in Path(r["path"]).parts: problems.append(f"artifact_references[{i}]: unsafe path")
   if not sha(r["sha256"]): problems.append(f"artifact_references[{i}]: sha256 malformed")
   if not isinstance(r["byte_count"],int) or isinstance(r["byte_count"],bool) or r["byte_count"]<0: problems.append(f"artifact_references[{i}]: byte_count malformed")
 if obj["outcome"] not in {"started","completed","verified","not_established","failed","missing_evidence"}: problems.append("unknown outcome")
 if not isinstance(obj["friction"],list) or any(not isinstance(x,str) or not x for x in obj["friction"]): problems.append("friction string list required")
 if "correctness" not in obj["boundary"] or "process evidence" not in obj["boundary"]: problems.append("boundary insufficient")
 blob=json.dumps(obj,sort_keys=True,ensure_ascii=False)
 if SECRET.search(blob): problems.append("secret-shaped output forbidden")
 return problems

def event(span,outcome,*,occurred_at=None,capture_quality="direct_capture",row_key=None,batch_id=None,artifact_references=None,friction=None):
 now=utcnow()
 return {"schema":SCHEMA,"event_id":str(uuid.uuid4()),"span":span,"occurred_at":occurred_at or now,"captured_at":now,"capture_quality":capture_quality,"row_key":row_key,"batch_id":batch_id,"artifact_references":artifact_references or [],"outcome":outcome,"friction":friction or [],"boundary":BOUNDARY}

def append_event(path:Path,obj) -> list[str]:
 problems=validate_event(obj)
 if problems: return problems
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("a",encoding="utf-8") as f: f.write(json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n")
 return []

def validate_jsonl(path:Path):
 problems=[]; count=0
 if not path.is_file(): return {"outcome":"not_established","problems":["event log missing"],"event_count":0}
 for n,line in enumerate(path.read_text(encoding="utf-8").splitlines(),1):
  if not line: continue
  count+=1
  try: obj=json.loads(line)
  except Exception: problems.append(f"line {n}: invalid json"); continue
  for p in validate_event(obj): problems.append(f"line {n}: {p}")
 return {"outcome":"verified" if not problems and count else "not_established","problems":problems if count else problems+["event log empty"],"event_count":count}
