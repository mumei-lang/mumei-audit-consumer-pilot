#!/usr/bin/env python3
"""Fail-closed validation for suppression decision provenance fixtures."""
import argparse
import json
import re
from pathlib import Path

try:
 from scripts.evidence_containment import evidence_components, pin_read_problems
except ModuleNotFoundError:
 from evidence_containment import evidence_components, pin_read_problems

J_SCHEMA="mumei-audit-consumer-pilot.suppression-decision-journal/v0"
S_SCHEMA="mumei-audit-consumer-pilot.report-suppression-sidecar/v0"
OUT_SCHEMA="mumei-audit-consumer-pilot.suppression-provenance-validation/v0"
J_KEYS={"schema","decisions","boundary"}
D_KEYS={"decision_id","finding_id","source_artifact_sha256","rule_id","rule_version","baseline_policy_sha256","decision_type","actor_type","created_at","rationale","scope","report_effects","supersedes","boundary"}
R_KEYS={"state","artifact_sha256","byte_count","summary"}
SCOPE_KEYS={"scope_type","targets","expires_at","review_at"}
E_KEYS={"report_id","effect"}
S_KEYS={"schema","report_id","report_sha256","decision_ids","counts","boundary"}
COUNT_KEYS={"suppressed_with_provenance","suppressed_missing_provenance","unsuppressed"}
DTYPES={"exclude","downgrade","baseline_match"}
ACTORS={"human","machine","automation"}
EFFECTS={"excluded_from_count","downgraded","baseline_matched"}

def strict(path,problems,label):
 def hook(pairs):
  out={}
  for k,v in pairs:
   if k in out: raise ValueError("duplicate")
   out[k]=v
  return out
 try: return json.loads(path.read_text(),object_pairs_hook=hook)
 except Exception: problems.append(f"{label}: unreadable strict json"); return None

def exact(obj,keys,label,problems):
 if not isinstance(obj,dict): problems.append(f"{label}: object required"); return False
 if set(obj)!=keys: problems.append(f"{label}: exact keys violation"); return False
 return True

def sha(v): return isinstance(v,str) and len(v)==64 and all(c in "0123456789abcdef" for c in v)
def text(v): return isinstance(v,str) and bool(v)
def timev(v): return isinstance(v,str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z",v or "") is not None

def validate(root:Path):
 problems=[]; inv={"decisions":0,"with_provenance":0,"missing_provenance":0}
 # Canonical pre-read closure for the two fixed JSON reads. The fixture root
 # is a user-selected harness input, but its contents are evidence: symlinked
 # root/components and symlinked/non-regular carriers at the fixed positions
 # are fail-closed before any byte is read. Absence yields no closure problem
 # — it stays ordinary unreadable-json semantics below.
 closure=[]
 for comp,display in evidence_components(root):
  if comp.is_symlink():closure.append(f'evidence path component is a symlink ({display})')
 for rel in ("suppression-journal.json","report-suppression-sidecar.json"):
  closure+=pin_read_problems(root,rel)
 if closure:
  return {"schema":OUT_SCHEMA,"outcome":"not_established","problems":["fixed evidence read closure — zero bytes read: "+'; '.join(closure[:3])],"inventory":inv,"boundary":"suppression provenance structure only; never correctness, adequacy, approval, justification, defect truth, detection, resolution, semantic equivalence, or outcome-quality evidence"}
 journal=strict(root/"suppression-journal.json",problems,"journal")
 sidecar=strict(root/"report-suppression-sidecar.json",problems,"sidecar")
 ids=set(); superseded=set()
 if isinstance(journal,dict) and exact(journal,J_KEYS,"journal",problems):
  if journal["schema"]!=J_SCHEMA: problems.append("journal schema mismatch")
  if "correctness" not in journal["boundary"] or "provenance" not in journal["boundary"]: problems.append("journal boundary insufficient")
  if not isinstance(journal["decisions"],list): problems.append("journal decisions: list required")
  else:
   for i,d in enumerate(journal["decisions"]):
    lab=f"decisions[{i}]"
    if not exact(d,D_KEYS,lab,problems): continue
    inv["decisions"]+=1
    if not text(d["decision_id"]): problems.append(f"{lab}: decision_id required")
    if d["decision_id"] in ids: problems.append(f"{lab}: duplicate decision_id")
    ids.add(d["decision_id"])
    if not text(d["finding_id"]): problems.append(f"{lab}: finding_id required")
    for f in ("source_artifact_sha256","baseline_policy_sha256"):
     if not sha(d[f]): problems.append(f"{lab}.{f}: malformed sha256")
    if not text(d["rule_id"]) or not text(d["rule_version"]): problems.append(f"{lab}: rule identity required")
    if d["decision_type"] not in DTYPES: problems.append(f"{lab}: unknown decision_type")
    if d["actor_type"] not in ACTORS: problems.append(f"{lab}: unknown actor_type")
    if not timev(d["created_at"]): problems.append(f"{lab}: created_at must be RFC3339 UTC seconds")
    r=d["rationale"]
    if exact(r,R_KEYS,lab+".rationale",problems):
     if r["state"] not in {"digest_pinned","missing_evidence"}: problems.append(f"{lab}.rationale: unknown state")
     if r["state"]=="digest_pinned":
      if not sha(r["artifact_sha256"]) or not isinstance(r["byte_count"],int) or isinstance(r["byte_count"],bool) or r["byte_count"]<0: problems.append(f"{lab}.rationale: digest pin malformed")
      inv["with_provenance"]+=1
     else:
      if r["artifact_sha256"] is not None or r["byte_count"] is not None: problems.append(f"{lab}.rationale: missing_evidence must carry null artifact pin")
      if not text(r["summary"]): problems.append(f"{lab}.rationale: missing rationale requires explicit summary")
      inv["missing_provenance"]+=1
    sc=d["scope"]
    if exact(sc,SCOPE_KEYS,lab+".scope",problems):
     if sc["scope_type"] not in {"finding","report","lane","cohort","global"}: problems.append(f"{lab}.scope: unknown scope_type")
     if not isinstance(sc["targets"],list): problems.append(f"{lab}.scope.targets: list required")
     for tf in ("expires_at","review_at"):
      if sc[tf] is not None and not timev(sc[tf]): problems.append(f"{lab}.scope.{tf}: malformed time")
    if not isinstance(d["report_effects"],list) or not d["report_effects"]: problems.append(f"{lab}: report_effects non-empty list required")
    else:
     for j,e in enumerate(d["report_effects"]):
      el=f"{lab}.report_effects[{j}]"
      if exact(e,E_KEYS,el,problems):
       if not text(e["report_id"]): problems.append(f"{el}: report_id required")
       if e["effect"] not in EFFECTS: problems.append(f"{el}: unknown effect")
    if d["supersedes"] is not None:
     if not text(d["supersedes"]): problems.append(f"{lab}: supersedes must be null or decision id")
     else: superseded.add(d["supersedes"])
    if "correctness" not in d["boundary"]: problems.append(f"{lab}: boundary insufficient")
 if isinstance(sidecar,dict) and exact(sidecar,S_KEYS,"sidecar",problems):
  if sidecar["schema"]!=S_SCHEMA: problems.append("sidecar schema mismatch")
  if not text(sidecar["report_id"]): problems.append("sidecar report_id required")
  if not sha(sidecar["report_sha256"]): problems.append("sidecar report digest malformed")
  if not isinstance(sidecar["decision_ids"],list) or any(not text(x) for x in sidecar["decision_ids"]): problems.append("sidecar decision_ids malformed")
  else:
   if len(set(sidecar["decision_ids"]))!=len(sidecar["decision_ids"]): problems.append("sidecar duplicate decision id")
   for x in sidecar["decision_ids"]:
    if journal is not None and x not in ids: problems.append(f"sidecar decision id absent from journal: {x}")
  if not exact(sidecar["counts"],COUNT_KEYS,"sidecar.counts",problems): pass
  else:
   for k,v in sidecar["counts"].items():
    if not isinstance(v,int) or isinstance(v,bool) or v<0: problems.append(f"sidecar.counts.{k}: non-negative integer required")
   if sidecar["counts"]["suppressed_with_provenance"]+sidecar["counts"]["suppressed_missing_provenance"]!=len(sidecar["decision_ids"]): problems.append("sidecar suppression counts do not equal decision id count")
  if "correctness" not in sidecar["boundary"]: problems.append("sidecar boundary insufficient")
 for old in superseded:
  if old not in ids: problems.append(f"superseded decision id absent: {old}")
 return {"schema":OUT_SCHEMA,"outcome":"verified" if not problems else "not_established","problems":problems,"inventory":inv,"boundary":"suppression provenance structure only; never correctness, adequacy, approval, justification, defect truth, detection, resolution, semantic equivalence, or outcome-quality evidence"}

def main():
 ap=argparse.ArgumentParser(); ap.add_argument("root",type=Path); a=ap.parse_args(); print(json.dumps(validate(a.root),sort_keys=True))
if __name__=="__main__": main()
