#!/usr/bin/env python3
"""Fail-closed structural validation for the measurement-series index."""
import argparse,json
from pathlib import Path
SCHEMA="mumei-audit-consumer-pilot.measurement-series-index/v0"
TOP={"schema","index_version","rounds","boundary"}
ROW={"round_id","lane_structure","defect_population","cohort_composition","guidance_versions","machinery_revisions","corpus","structural_notes","source_references"}
LANE_ENTRY={"state","lane","plan_digest","guidance_sha256","adopted_rows","generation_refused_rows","measured_rows","cohorts_measured"}
ROUNDS={"round-1","round-2","round-3","round-4","round-5","round-6","round-7"}
def strict(path,problems):
 def hook(pairs):
  out={}
  for k,v in pairs:
   if k in out: raise ValueError("duplicate")
   out[k]=v
  return out
 try:return json.loads(path.read_text(),object_pairs_hook=hook)
 except Exception:problems.append("index unreadable strict json");return None
def sha(v):return isinstance(v,str) and len(v)==64 and all(c in "0123456789abcdef" for c in v)
def validate(path:Path):
 problems=[]; inv={"rounds":0,"established_fields":0,"partial_fields":0,"not_established_fields":0}
 doc=strict(path,problems)
 if not isinstance(doc,dict):return out(False,problems,inv)
 if set(doc)!=TOP:problems.append("index exact keys violation")
 if doc.get("schema")!=SCHEMA:problems.append("schema mismatch")
 if doc.get("index_version")!="v0":problems.append("index_version mismatch")
 rows=doc.get("rounds")
 if not isinstance(rows,list) or len(rows)!=7:problems.append("rounds must contain exactly seven rounds")
 else:
  ids=[]
  for i,r in enumerate(rows):
   lab=f"rounds[{i}]"
   want=set(ROW)|({"lane_entries"} if isinstance(r,dict) and r.get("round_id")=="round-7" else set())
   if not isinstance(r,dict) or set(r)!=want:problems.append(f"{lab}: exact keys violation");continue
   ids.append(r["round_id"])
   if r["round_id"] not in ROUNDS:problems.append(f"{lab}: unknown round_id")
   if r["lane_structure"] not in {"single_lane","split_lanes"}:problems.append(f"{lab}: unknown lane_structure")
   for field in ("defect_population","cohort_composition","guidance_versions","machinery_revisions","corpus"):
    v=r[field]
    if not isinstance(v,dict) or v.get("state") not in {"established","partial","not_established"}:problems.append(f"{lab}.{field}: explicit state required");continue
    inv[v["state"]+"_fields"]+=1
    if v["state"]=="established" and not any(k.endswith("sha256") or k in {"row_count","row_count_per_lane","training","confirmatory","held_out","auxiliary","mumei_demo_commit","case_count","generation_count"} for k in v):problems.append(f"{lab}.{field}: established state lacks machine-checkable content")
   for k,v in r["guidance_versions"].items():
    if k.endswith("sha256") and not sha(v):problems.append(f"{lab}.guidance_versions.{k}: malformed sha256")
   if r["round_id"]=="round-7":
    if r["lane_structure"]!="split_lanes":problems.append("round-7 must be split_lanes")
    if r["cohort_composition"].get("training")!=30 or r["cohort_composition"].get("confirmatory")!=21 or r["cohort_composition"].get("held_out")!=15 or r["cohort_composition"].get("auxiliary")!=21:problems.append("round-7 cohort composition mismatch")
    lanes=r.get("lane_entries")
    if not isinstance(lanes,dict) or set(lanes)!={"protection","naturalistic"}:problems.append("round-7 lane_entries must cover protection and naturalistic exactly")
    else:
     for lname,le in lanes.items():
      if not isinstance(le,dict) or set(le)!=LANE_ENTRY:problems.append(f"round-7 lane_entries.{lname}: exact keys violation");continue
      if le["state"]!="established" or le["lane"]!=lname:problems.append(f"round-7 lane_entries.{lname}: established lane identity mismatch")
      if not sha(le["plan_digest"]) or not sha(le["guidance_sha256"]):problems.append(f"round-7 lane_entries.{lname}: malformed digest")
      if le["adopted_rows"]+le["generation_refused_rows"]!=87:problems.append(f"round-7 lane_entries.{lname}: exact coverage must total 87")
      if le["measured_rows"]!=le["adopted_rows"]:problems.append(f"round-7 lane_entries.{lname}: measured rows must equal adopted rows")
      if sorted(le["cohorts_measured"])!=sorted(set(le["cohorts_measured"])) or any(c not in {"training","confirmatory","held_out","auxiliary"} for c in le["cohorts_measured"]):problems.append(f"round-7 lane_entries.{lname}: cohorts_measured invalid")
   if not isinstance(r["structural_notes"],list) or any(not isinstance(x,str) or not x for x in r["structural_notes"]):problems.append(f"{lab}: structural_notes malformed")
   if not isinstance(r["source_references"],list):problems.append(f"{lab}: source_references list required")
  if set(ids)!=ROUNDS or len(ids)!=len(set(ids)):problems.append("round ids must be round-1 through round-7 exactly once")
 inv["rounds"]=len(rows) if isinstance(rows,list) else 0
 if "correctness" not in doc.get("boundary","") or "not_established" not in doc.get("boundary",""):problems.append("boundary insufficient")
 return out(not problems,problems,inv)
def out(ok,problems,inv):return {"schema":"mumei-audit-consumer-pilot.measurement-series-index-validation/v0","outcome":"verified" if ok else "not_established","problems":problems,"inventory":inv,"boundary":"series index structure only; never correctness, adequacy, approval, measurement truth, semantic equivalence, copy intent, resolution truth, productivity, or outcome-quality evidence"}
def main():
 ap=argparse.ArgumentParser();ap.add_argument("index",type=Path);a=ap.parse_args();print(json.dumps(validate(a.index),sort_keys=True))
if __name__=="__main__":main()
