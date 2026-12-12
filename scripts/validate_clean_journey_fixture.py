#!/usr/bin/env python3
"""Fail-closed validator for canonical T7 journey fixture manifests."""
import argparse
import hashlib
import json
from pathlib import Path

try:
 import evidence_containment as ec
except ImportError:
 import sys as _sysc
 _sysc.path.insert(0,str(Path(__file__).resolve().parent))
 import evidence_containment as ec

SCHEMA="mumei-audit-consumer-pilot.clean-journey-fixture/v0"
TOP={"schema","fixture_id","fixture_family","source_execution","evidence_root","artifact_index_path","cleanliness","established_criteria","not_measurable_criteria","declared_deviations","required_records","boundary"}
CRITERIA={"C1","C2","C3","C4","C5","C6","C7"}
REQUIRED_RECORDS={"raw/execution-start-record.json","raw/gate-reading-record.json","raw/noise-gate-inputs.json","raw/noise-gate-results.json","raw/friction-log.json","raw/reviewer-time-events.jsonl","raw/periodic-lane/run-metadata.json","raw/periodic-lane/freshness-validation.json","raw/suppression-governance-validation.stdout.json"}
DEVIATIONS={"preexisting_adoption_state","workflow_dispatch_permission_failure","historical_suppression_rationale_unavailable","reviewer_time_logging_backfilled","periodic_trigger_ordering_deviation","preregistration_prose_timestamp_imprecise"}

def strict(path,problems,label):
 def hook(pairs):
  out={}
  for k,v in pairs:
   if k in out: raise ValueError("duplicate key")
   out[k]=v
  return out
 try: return json.loads(path.read_text(),object_pairs_hook=hook)
 except Exception: problems.append(f"{label}: unreadable strict json"); return None

def exact(obj,keys,label,problems):
 if not isinstance(obj,dict): problems.append(f"{label}: object required"); return False
 if set(obj)!=keys: problems.append(f"{label}: exact keys violation"); return False
 return True

def sha256(p): return hashlib.sha256(p.read_bytes()).hexdigest(),p.stat().st_size

def validate(repo:Path,fixture_path:Path):
 problems=[]; inventory={}
 fixture=strict(fixture_path,problems,"fixture")
 if fixture is not None and exact(fixture,TOP,"fixture",problems):
  if fixture["schema"]!=SCHEMA: problems.append("fixture schema mismatch")
  if fixture["fixture_family"] not in {"real-compat","synthetic-clean","synthetic-deviation-matrix"}: problems.append("unknown fixture_family")
  if fixture["fixture_family"]=="real-compat" and fixture["cleanliness"]!="not_clean_real_execution": problems.append("real-compat fixture must not be relabeled clean")
  if fixture["fixture_family"]=="synthetic-clean" and fixture["declared_deviations"]: problems.append("synthetic-clean fixture cannot declare deviations")
  if fixture["source_execution"]!="t7-fifth": problems.append("source_execution mismatch")
  for field in ("established_criteria","not_measurable_criteria","declared_deviations","required_records"):
   if not isinstance(fixture[field],list) or any(not isinstance(x,str) or not x for x in fixture[field]): problems.append(f"{field}: string list required")
  if any(c not in CRITERIA for c in fixture["established_criteria"]+fixture["not_measurable_criteria"]): problems.append("unknown criterion token")
  if set(fixture["established_criteria"])&set(fixture["not_measurable_criteria"]): problems.append("criterion classification overlap")
  if any(d not in DEVIATIONS for d in fixture["declared_deviations"]): problems.append("unknown declared deviation")
  if set(fixture["established_criteria"]+fixture["not_measurable_criteria"])!=CRITERIA: problems.append("criteria coverage must be exactly C1-C7")
  if set(fixture["required_records"])!=REQUIRED_RECORDS: problems.append("required_records must match the canonical T7 fifth record set")
  boundary=fixture["boundary"]
  if not isinstance(boundary,str) or "not a clean synthetic journey" not in boundary or "correctness" not in boundary: problems.append("boundary must deny clean-synthetic relabeling and correctness evidence")
 if problems:
  return {"schema":"mumei-audit-consumer-pilot.clean-journey-fixture-validation/v0","outcome":"not_established","problems":problems,"inventory":inventory,"boundary":"fixture structure only; never correctness, adequacy, approval, adoption success, productivity, semantic equivalence, lane reliability, or outcome-quality evidence"}
 erel=fixture["evidence_root"]
 if ec.strict_relpath(erel) is None:
  problems.append("evidence_root is not a strict contained POSIX relpath")
  return {"schema":"mumei-audit-consumer-pilot.clean-journey-fixture-validation/v0","outcome":"not_established","problems":problems,"inventory":inventory,"boundary":"fixture structure only; never correctness, adequacy, approval, adoption success, productivity, semantic equivalence, lane reliability, or outcome-quality evidence"}
 root=repo/erel
 if ec.bundle_entry_gate(root,"clean-journey evidence",problems):
  return {"schema":"mumei-audit-consumer-pilot.clean-journey-fixture-validation/v0","outcome":"not_established","problems":problems,"inventory":inventory,"boundary":"fixture structure only; never correctness, adequacy, approval, adoption success, productivity, semantic equivalence, lane reliability, or outcome-quality evidence"}
 irel=fixture["artifact_index_path"]
 irp=ec.pin_read_problems(root,irel) if isinstance(irel,str) else ["artifact_index_path is not a string"]
 if irp:
  problems.extend(irp);index=None
  problems.append("artifact digest index missing")
  index_path=root/"__unreadable__"
 else:
  index_path=root/irel
  index=strict(index_path,problems,"artifact-digest-index") if index_path.is_file() else None
  if not index_path.is_file(): problems.append("artifact digest index missing")
 files=[]
 if isinstance(index,dict):
  if index.get("execution")!=fixture["source_execution"]: problems.append("artifact index execution mismatch")
  if not isinstance(index.get("files"),list) or not index["files"]: problems.append("artifact index files missing")
  else: files=index["files"]
 seen=set()
 for i,entry in enumerate(files):
  label=f"artifact index files[{i}]"
  if not isinstance(entry,dict) or set(entry)!={"path","sha256","byte_count"}: problems.append(f"{label}: exact keys violation"); continue
  rel=entry["path"]
  if not isinstance(rel,str) or Path(rel).is_absolute() or ".." in Path(rel).parts: problems.append(f"{label}: unsafe path"); continue
  rp=ec.pin_read_problems(root,rel)
  if rp: problems.extend(f"{label}: {m}" for m in rp); continue
  target=root/rel
  if not target.is_file(): problems.append(f"{label}: missing bytes"); continue
  digest,size=sha256(target)
  if digest!=entry["sha256"] or size!=entry["byte_count"]: problems.append(f"{label}: digest or byte count mismatch")
  seen.add(rel)
 for rel in fixture["required_records"]:
  if rel not in seen: problems.append(f"required record missing from digest index: {rel}")
 inventory["indexed_files"]=len(seen)
 noise=strict(root/"raw/noise-gate-results.json",problems,"noise-gate-results")
 if isinstance(noise,dict):
  results=noise.get("results")
  if not isinstance(results,list): problems.append("noise-gate results missing")
  else:
   decisions={r.get("criterion"):r.get("result",{}).get("decision") for r in results if isinstance(r,dict)}
   for c in fixture["established_criteria"]:
    if decisions.get(c)!="established": problems.append(f"{c}: expected established noise-gate decision")
   for c in fixture["not_measurable_criteria"]:
    if decisions.get(c)!="not-measurable": problems.append(f"{c}: expected not-measurable noise-gate decision")
 friction=strict(root/"raw/friction-log.json",problems,"friction-log")
 if isinstance(friction,dict):
  tags={e.get("tag") for e in friction.get("entries",[]) if isinstance(e,dict)}
  for tag in ("preexisting_adoption_state","workflow_dispatch_permission_failure","historical_suppression_rationale_unavailable","reviewer_time_logging_backfilled"):
   if tag not in tags: problems.append(f"friction tag missing: {tag}")
 inventory["declared_deviation_count"]=len(fixture["declared_deviations"])
 return {"schema":"mumei-audit-consumer-pilot.clean-journey-fixture-validation/v0","outcome":"verified" if not problems else "not_established","problems":problems,"inventory":inventory,"boundary":"fixture structure only; never correctness, adequacy, approval, adoption success, productivity, semantic equivalence, lane reliability, or outcome-quality evidence"}

def main():
 ap=argparse.ArgumentParser(); ap.add_argument("repo",type=Path); ap.add_argument("fixture",type=Path); a=ap.parse_args(); print(json.dumps(validate(a.repo,a.fixture),sort_keys=True))
if __name__=="__main__": main()
