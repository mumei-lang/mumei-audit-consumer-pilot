#!/usr/bin/env python3
"""Fail-closed validator for stepwise T7 golden-path artifacts."""
import argparse,json
from pathlib import Path
try:
 import evidence_containment as ec
except ImportError:
 import sys as _sysc
 _sysc.path.insert(0,str(Path(__file__).resolve().parent))
 import evidence_containment as ec
SCHEMA="mumei-audit-consumer-pilot.golden-path/v0"
RESULT="mumei-audit-consumer-pilot.golden-path-validation/v0"
TOP={"schema","golden_path_id","source_fixture","step_order","steps","boundary"}
STEP={"step_id","actor","action","required_inputs","expected_records","failure_rule"}
ORDER=["pre_register","capture_start","read_noise_gate_inputs","execute_noise_gate","capture_periodic_lane","capture_suppression_governance","record_friction","record_reviewer_time","validate_closeout"]
ACTORS={"consumer_operator","consumer_validator"}
def strict(path,problems):
 def hook(pairs):
  out={}
  for k,v in pairs:
   if k in out:raise ValueError("duplicate key")
   out[k]=v
  return out
 try:return json.loads(path.read_text(),object_pairs_hook=hook)
 except Exception:problems.append(f"{path}: unreadable strict json");return None
def exact(obj,keys,label,problems):
 if not isinstance(obj,dict):problems.append(f"{label}: object required");return False
 if set(obj)!=keys:problems.append(f"{label}: exact keys violation");return False
 return True
def validate(repo:Path,path:Path):
 problems=[];doc=strict(path,problems)
 if doc is None:return out(problems,{})
 if exact(doc,TOP,"golden path",problems):
  if doc["schema"]!=SCHEMA:problems.append("schema mismatch")
  if doc["golden_path_id"]!="t7-consumer-journey/v0":problems.append("golden_path_id mismatch")
  if doc["step_order"]!=ORDER:problems.append("step_order exact sequence mismatch")
  steps=doc["steps"]
  if not isinstance(steps,list) or len(steps)!=len(ORDER):problems.append("steps must cover step_order exactly")
  else:
   ids=[]
   for i,s in enumerate(steps):
    lab=f"steps[{i}]"
    if not exact(s,STEP,lab,problems):continue
    ids.append(s["step_id"])
    if s["actor"] not in ACTORS:problems.append(f"{lab}: unknown actor")
    if not isinstance(s["required_inputs"],list) or any(x not in ORDER for x in s["required_inputs"]):problems.append(f"{lab}: required_inputs must reference known steps")
    if s["step_id"] in s["required_inputs"]:problems.append(f"{lab}: self dependency")
    if not isinstance(s["expected_records"],list) or not s["expected_records"]:problems.append(f"{lab}: expected_records required")
    if not all(isinstance(x,str) and not Path(x).is_absolute() and ".." not in Path(x).parts for x in s["expected_records"]):problems.append(f"{lab}: unsafe expected record path")
    if not isinstance(s["failure_rule"],str) or "not_established" not in s["failure_rule"] and "remain" not in s["failure_rule"] and "cannot" not in s["failure_rule"] and "makes closeout" not in s["failure_rule"]:problems.append(f"{lab}: failure_rule must be fail-closed")
   if ids!=ORDER:problems.append("steps exact sequence mismatch")
   pos={x:i for i,x in enumerate(ids)}
   for s in steps:
    if isinstance(s,dict) and all(isinstance(x,str) for x in s.get("required_inputs",[])):
     for dep in s["required_inputs"]:
      if pos.get(dep,999)>=pos.get(s.get("step_id"),-1):problems.append(f"{s.get('step_id')}: dependency must precede step")
  sf=doc["source_fixture"]
  srp=ec.pin_read_problems(repo,sf) if isinstance(sf,str) else ["source_fixture path is not a string"]
  if srp:problems.extend(srp);fixture=None
  elif isinstance(sf,str) and not Path(sf).is_absolute():fixture=strict(repo/sf,problems)
  else:fixture=None
  if fixture is not None:
   if fixture.get("source_execution")!="t7-fifth":problems.append("source fixture execution mismatch")
   records=set(fixture.get("required_records",[]))
   expected={r for s in steps if isinstance(s,dict) for r in s.get("expected_records",[]) if isinstance(r,str) and r.startswith("raw/")}
   missing=records-expected
   if missing:problems.append("required fixture records unmapped: "+",".join(sorted(missing)))
  if "never correctness" not in doc["boundary"] or "not a clean synthetic journey" not in doc["boundary"]:problems.append("boundary insufficient")
 return out(problems,{"steps":len(doc.get("steps",[])),"step_order":len(doc.get("step_order",[]))})
def out(problems,inv):return {"schema":RESULT,"outcome":"verified" if not problems else "not_established","problems":problems,"inventory":inv,"boundary":"golden-path structure only; never correctness, adequacy, approval, adoption success, productivity, semantic equivalence, lane reliability, operational success, or outcome-quality evidence"}
def main():
 ap=argparse.ArgumentParser();ap.add_argument("repo",type=Path);ap.add_argument("golden_path",type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.golden_path),sort_keys=True))
if __name__=="__main__":main()
