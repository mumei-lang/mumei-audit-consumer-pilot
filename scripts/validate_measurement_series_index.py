#!/usr/bin/env python3
"""Fail-closed structural validation for the measurement-series index.

Vendored-evidence trust boundary: the hardcoded round1-7 plan/report/benchmark/
prompt reads below are fixed evidence paths composed from the repository root,
not operator-supplied trusted input. Every byte read passes through the shared
pre-read containment closure (``evidence_containment.pin_read_problems`` /
``fixed_tree_root_problems``): symlinked/non-regular targets and parent
components yield zero bytes read, and prompt globs only enumerate entries
after the prompts tree root itself is closed. Absence stays ordinary missing
evidence with the legacy degradation semantics unchanged.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import evidence_containment as ec

SCHEMA="mumei-audit-consumer-pilot.measurement-series-index/v0"
TOP={"schema","index_version","rounds","cross_round_links","boundary"}
ROW={"round_id","lane_structure","defect_population","cohort_composition","guidance_versions","machinery_revisions","corpus","structural_notes","source_references"}
LANE_ENTRY={"state","lane","plan_digest","guidance_sha256","adopted_rows","generation_refused_rows","measured_rows","cohorts_measured"}
LINK={"from_round","to_round","state","defect_population_relation","corpus_chain_state","predecessor_corpus_sha256","successor_corpus_sha256","reason","evidence_references"}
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
def load_json(path,repo=None,problems=None,label=None):
 def hook(pairs):
  out={}
  for k,v in pairs:
   if k in out:raise ValueError("duplicate")
   out[k]=v
  return out
 try:
  if repo is not None:
   rel=str(path.relative_to(repo))
   text=ec.guarded_fixed_read_text(repo,rel,label or rel,problems if problems is not None else [])
   if text is None:return None
   return json.loads(text,object_pairs_hook=hook)
  return json.loads(path.read_text(),object_pairs_hook=hook)
 except Exception:return None
def infer_repo(path):
 try:
  if path.parent.name=="measurement-series-index" and path.parent.parent.name=="series":return path.parent.parent.parent
 except Exception:pass
 return None
def rowmap(rows):return {(x.get("id"),x.get("run")):x for x in rows if isinstance(x,dict)}
def deep_round67(repo,doc,problems,inv):
 rounds={r.get("round_id"):r for r in doc.get("rounds",[]) if isinstance(r,dict)}
 r6=load_json(repo/"evidence/iteration2-real-bundles/round6/inputs/baseline_report_round6.json",repo,problems,"round6 baseline report")
 p6=load_json(repo/"evidence/iteration2-real-bundles/round6/plan.json",repo,problems,"round6 plan")
 lanes={x:load_json(repo/f"evidence/iteration2-real-bundles/round7/{x}/iteration1.json",repo,problems,f"round7 {x} iteration1") for x in ("protection","naturalistic")}
 plans={x:load_json(repo/f"evidence/iteration2-real-bundles/round7/{x}/plan.json",repo,problems,f"round7 {x} plan") for x in ("protection","naturalistic")}
 if not all(isinstance(x,dict) for x in [r6,p6,*lanes.values(),*plans.values()]):problems.append("round-6/7 cross-round evidence unreadable");return
 rows6=rowmap(r6.get("rows",[]))
 if len(rows6)!=75:problems.append("round-6 cross-round evidence must contain exactly 75 unique rows")
 defects6={k[0] for k in rows6}
 if len(defects6)!=15:problems.append("round-6 defect population must contain exactly 15 defect ids")
 idx6=rounds.get("round-6",{});idx7=rounds.get("round-7",{})
 pin6=r6.get("pins",{}).get("vendored_inputs",{}).get("llm_contract_benchmark_round6_v2.json",{}).get("sha256")
 if pin6!=idx6.get("corpus",{}).get("sha256"):problems.append("round-6 corpus digest does not match freeze-input pin")
 if p6.get("plan_digest")!=idx6.get("defect_population",{}).get("plan_digest"):problems.append("round-6 plan digest does not match index")
 for lane,artifact in lanes.items():
  rows7=rowmap(artifact.get("rows",[]));plan=plans[lane]
  if len(rows7)!=87:problems.append(f"round-7 {lane}: cross-round evidence must contain exactly 87 unique rows")
  if {k[0] for k in rows7}!=defects6:problems.append(f"round-7 {lane}: defect population differs from round-6")
  missing=[k for k in rows6 if k not in rows7]
  changed=[k for k in rows6 if k in rows7 and rows6[k]!=rows7[k]]
  if missing or changed:problems.append(f"round-7 {lane}: round-6 base row objects are not preserved exactly")
  ext=[k for k in rows7 if k not in rows6]
  if len(ext)!=12 or any(k[1] not in {6,7} for k in ext):problems.append(f"round-7 {lane}: extension rows must be exactly 12 run-6/7 rows")
  pin=artifact.get("pins",{}).get("vendored_inputs",{}).get("llm_contract_benchmark_round7_v3.json",{}).get("sha256")
  if pin!=idx7.get("corpus",{}).get("sha256"):problems.append(f"round-7 {lane}: corpus digest does not match freeze-input pin")
  if plan.get("plan_digest")!=idx7.get("lane_entries",{}).get(lane,{}).get("plan_digest"):problems.append(f"round-7 {lane}: plan digest does not match index")
  cohorts=plan.get("cohorts",{})
  for cname,expected in {"training":30,"confirmatory":21,"held_out":15,"auxiliary":21}.items():
   if cohorts.get(cname,{}).get("denominators",{}).get("rows")!=expected:problems.append(f"round-7 {lane}: {cname} row count mismatch")
  stable=[x for cname in ("training","held_out") for x in cohorts.get(cname,{}).get("keys",[])]
  if any(isinstance(x,dict) and x.get("run") not in {1,2,3,4,5} for x in stable):problems.append(f"round-7 {lane}: training/held_out contain extension runs")
  inv["round67_base_rows_verified"]=inv.get("round67_base_rows_verified",0)+sum(1 for k in rows6 if rows6.get(k)==rows7.get(k))
 inv["round67_defect_ids_verified"]=len(defects6)

def plan_keys(plan):
 return {(x.get("id"),x.get("run")) for c in ("training","confirmatory","held_out","auxiliary") for x in plan.get("cohorts",{}).get(c,{}).get("keys",[]) if isinstance(x,dict)}
def deep_rounds15(repo,doc,problems,inv):
 rounds={r.get("round_id"):r for r in doc.get("rounds",[]) if isinstance(r,dict)}
 plans={};keysets={};corpus={}
 import hashlib
 for i in range(1,6):
  root=repo/f"evidence/iteration2-real-bundles/round{i}"
  round_rel=f"evidence/iteration2-real-bundles/round{i}"
  plan=load_json(root/"plan.json",repo,problems,f"round-{i} plan");bench=load_json(root/"inputs/benchmark.json",repo,problems,f"round-{i} benchmark")
  if not isinstance(plan,dict) or not isinstance(bench,dict):problems.append(f"round-{i} evidence unreadable");return
  plans[i]=plan;keysets[i]=plan_keys(plan)
  bench_bytes=ec.guarded_fixed_read_bytes(repo,f"{round_rel}/inputs/benchmark.json",f"round-{i} benchmark bytes",problems)
  if bench_bytes is None:problems.append(f"round-{i} benchmark bytes unreadable");return
  corpus[i]=hashlib.sha256(bench_bytes).hexdigest()
  idx=rounds.get(f"round-{i}",{})
  counts={c:len(plan.get("cohorts",{}).get(c,{}).get("keys",[])) for c in ("training","confirmatory","held_out","auxiliary")}
  if idx.get("defect_population",{}).get("row_count")!=len(keysets[i]) or idx.get("defect_population",{}).get("defect_count")!=len({k[0] for k in keysets[i]}):problems.append(f"round-{i}: defect population does not recompute")
  if idx.get("defect_population",{}).get("plan_digest")!=plan.get("plan_digest"):problems.append(f"round-{i}: plan digest does not match index")
  cc=idx.get("cohort_composition",{})
  if any(cc.get(c)!=n for c,n in counts.items()):problems.append(f"round-{i}: cohort composition does not recompute")
  lines=[]
  prompts_rel=f"{round_rel}/generation/prompts"
  tree_closure=ec.fixed_tree_root_problems(repo,prompts_rel)
  if tree_closure:
   problems.extend(f"round-{i}: {x}" for x in tree_closure)
  else:
   # recursive no-follow whole-tree gate: the root closure alone is not enough —
   # a nested child symlink inside the prompts tree would redirect enumeration
   # outside the bundle before any per-file closure could run. The glob only
   # enumerates after the canonical symlink/non-regular scans (os.walk with
   # followlinks=False — never descends into symlinked directories) pass.
   prompts_root=root/"generation/prompts"
   contaminated=ec.reject_symlink_contamination(prompts_root,f"round-{i} prompts",problems)
   contaminated=ec.reject_non_regular_contamination(prompts_root,f"round-{i} prompts",problems) or contaminated
   if contaminated:
    pass
   else:
    try:
     for pp in sorted(prompts_root.glob("*/*.txt")):
      try:entry_rel=str(pp.relative_to(repo))
      except ValueError:continue
      entry_text=ec.guarded_fixed_read_text(repo,entry_rel,f"round-{i} prompt {entry_rel}",problems)
      if entry_text is None:continue
      lines.extend(x for x in entry_text.splitlines() if x.startswith("defect-agnostic strengthening principles:"))
    except Exception:pass
  if not lines or len(set(lines))!=1:problems.append(f"round-{i}: guidance line is not uniform across vendored prompts")
  elif hashlib.sha256(lines[0].encode()).hexdigest()!=idx.get("guidance_versions",{}).get("sha256"):problems.append(f"round-{i}: guidance digest does not recompute")
  me=plan.get("measurement_executor",{})
  mr=idx.get("machinery_revisions",{})
  if mr.get("mumei_demo_commit")!=me.get("source_commit") or mr.get("binary_sha256")!=me.get("binary_sha256") or mr.get("version")!=me.get("version"):problems.append(f"round-{i}: machinery revision does not recompute")
  ci=idx.get("corpus",{})
  if ci.get("sha256")!=corpus[i] or ci.get("case_count")!=len(bench.get("cases",[])):problems.append(f"round-{i}: corpus digest/case count does not recompute")
  inv[f"round{i}_rows_verified"]=len(keysets[i])
 bench6=ec.guarded_fixed_read_bytes(repo,"evidence/iteration2-real-bundles/round6/inputs/benchmark.json","round-6 benchmark bytes",problems)
 if bench6 is None:problems.append("round-6 benchmark bytes unreadable")
 else:corpus[6]=hashlib.sha256(bench6).hexdigest()
 expected={1:"expansion_machine_verified",2:"expansion_machine_verified",3:"expansion_machine_verified",4:"same_defect_population_same_rows",5:"same_defect_population_extended_runs"}
 for link in doc.get("cross_round_links",[])[:5]:
  a=int(link.get("from_round","round-0").split("-")[-1]);b=int(link.get("to_round","round-0").split("-")[-1])
  if link.get("state")!="established" or link.get("corpus_chain_state")!="established":problems.append(f"round-{a}→{b}: link must be established after vendored backfill")
  if link.get("defect_population_relation")!=expected.get(a):problems.append(f"round-{a}→{b}: population relation mismatch")
  if link.get("predecessor_corpus_sha256")!=corpus.get(a) or link.get("successor_corpus_sha256")!=corpus.get(b):problems.append(f"round-{a}→{b}: corpus chain digests do not recompute")
  if a in keysets and b in keysets:
   if a<=4:
    if not keysets[a]<=keysets[b]:problems.append(f"round-{a}→{b}: predecessor rows are not preserved")
    if a==4 and keysets[a]!=keysets[b]:problems.append("round-4→5: row sets must be identical")
   if a==5 and ({k[0] for k in keysets[a]}!={k[0] for k in keysets[b]} or not keysets[a]<=keysets[b]):problems.append("round-5→6: same defect population with preserved rows does not recompute")
 inv["rounds15_links_verified"]=5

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
 links=doc.get("cross_round_links")
 expected=[("round-1","round-2"),("round-2","round-3"),("round-3","round-4"),("round-4","round-5"),("round-5","round-6"),("round-6","round-7")]
 if not isinstance(links,list) or len(links)!=6:problems.append("cross_round_links must contain exactly six consecutive links")
 else:
  seen=[]
  for i,link in enumerate(links):
   lab=f"cross_round_links[{i}]"
   if not isinstance(link,dict) or set(link)!=LINK:problems.append(f"{lab}: exact keys violation");continue
   pair=(link["from_round"],link["to_round"]);seen.append(pair)
   if pair not in expected:problems.append(f"{lab}: non-consecutive round pair")
   if link["state"] not in {"established","partial","not_established"}:problems.append(f"{lab}: unknown state")
   if link["defect_population_relation"] not in {"not_established","expansion_declared","expansion_machine_verified","same_defect_population_same_rows","same_defect_population_extended_runs"}:problems.append(f"{lab}: unknown defect population relation")
   if link["corpus_chain_state"] not in {"established","partial","not_established"}:problems.append(f"{lab}: unknown corpus chain state")
   for key in ("predecessor_corpus_sha256","successor_corpus_sha256"):
    if link[key] is not None and not sha(link[key]):problems.append(f"{lab}.{key}: malformed sha256")
   if not isinstance(link["reason"],str) or not link["reason"]:problems.append(f"{lab}: reason required")
   if not isinstance(link["evidence_references"],list):problems.append(f"{lab}: evidence_references list required")
  if seen!=expected:problems.append("cross_round_links must be ordered round-1→2 through round-6→7")
  r67=links[-1]
  if r67.get("state")!="established" or r67.get("defect_population_relation")!="same_defect_population_extended_runs" or r67.get("corpus_chain_state")!="established":problems.append("round-6→7 link must be established same-population extended-runs chain")
  r6=next((r for r in rows if isinstance(r,dict) and r.get("round_id")=="round-6"),{}) if isinstance(rows,list) else {}
  r7=next((r for r in rows if isinstance(r,dict) and r.get("round_id")=="round-7"),{}) if isinstance(rows,list) else {}
  if r67.get("predecessor_corpus_sha256")!=r6.get("corpus",{}).get("sha256") or r67.get("successor_corpus_sha256")!=r7.get("corpus",{}).get("sha256"):problems.append("round-6→7 corpus chain digests do not match index")
  repo=infer_repo(path)
  if repo is not None and not problems:
   deep_rounds15(repo,doc,problems,inv)
   if not problems:deep_round67(repo,doc,problems,inv)
 inv["rounds"]=len(rows) if isinstance(rows,list) else 0
 if "correctness" not in doc.get("boundary","") or "not_established" not in doc.get("boundary",""):problems.append("boundary insufficient")
 return out(not problems,problems,inv)
def out(ok,problems,inv):return {"schema":"mumei-audit-consumer-pilot.measurement-series-index-validation/v0","outcome":"verified" if ok else "not_established","problems":problems,"inventory":inv,"boundary":"series index structure only; never correctness, adequacy, approval, measurement truth, semantic equivalence, copy intent, resolution truth, productivity, or outcome-quality evidence"}
def main():
 ap=argparse.ArgumentParser();ap.add_argument("index",type=Path);a=ap.parse_args();print(json.dumps(validate(a.index),sort_keys=True))
if __name__=="__main__":main()
