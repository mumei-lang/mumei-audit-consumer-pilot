#!/usr/bin/env python3
"""Canonical consumer acceptance-vocabulary alias validation and scan machinery."""
import argparse,json,sys
from pathlib import Path
SCHEMA="mumei-audit-consumer-pilot.acceptance-vocabulary-canonicalization/v0"
RESULT="mumei-audit-consumer-pilot.acceptance-vocabulary-canonicalization-validation/v0"
TOP={"schema","profile_version","created_at","canonical_tokens","aliases","machine_readable_rule","historical_rewrite","unmapped_token_rule","boundary"}
CANONICAL={"aligned","complete","completed","diverged","established","failed","incomplete","invalid","missing_evidence","not_established","not_measurable","partial","success","verified"}
ALIASES={"not-established":"not_established","not-measurable":"not_measurable"}
STATUS_KEYS={"outcome","status","verdict","decision","state"}
def strict(path,problems):
 def hook(pairs):
  out={}
  for k,v in pairs:
   if k in out: raise ValueError("duplicate key")
   out[k]=v
  return out
 try:return json.loads(path.read_text(),object_pairs_hook=hook)
 except Exception as e:problems.append(f"{path}: strict JSON unreadable: {e.__class__.__name__}");return None
def exact(obj,keys,label,problems):
 if not isinstance(obj,dict):problems.append(f"{label}: object required");return False
 if set(obj)!=keys:problems.append(f"{label}: exact keys violation");return False
 return True
def validate_profile(doc):
 problems=[]
 if not exact(doc,TOP,"profile",problems):return problems
 if doc["schema"]!=SCHEMA:problems.append("schema mismatch")
 if doc["profile_version"]!="v0":problems.append("profile_version mismatch")
 if set(doc["canonical_tokens"])!=CANONICAL or len(doc["canonical_tokens"])!=len(set(doc["canonical_tokens"])):problems.append("canonical_tokens closed set mismatch")
 if doc["aliases"]!=ALIASES:problems.append("aliases exact mapping mismatch")
 if any(k in CANONICAL or v not in CANONICAL for k,v in doc["aliases"].items()):problems.append("alias source/target collision")
 if doc["historical_rewrite"]!="prohibited":problems.append("historical rewrite must remain prohibited")
 if doc["unmapped_token_rule"]!="fail_closed":problems.append("unmapped token rule must be fail_closed")
 if "never semantic equivalence" not in doc["boundary"] or "correctness" not in doc["boundary"]:problems.append("boundary insufficient")
 return problems
def walk(obj,path,out):
 if isinstance(obj,dict):
  for k,v in obj.items():
   if k in STATUS_KEYS and isinstance(v,str):out.append((f"{path}.{k}" if path else k,v))
   walk(v,f"{path}.{k}" if path else k,out)
 elif isinstance(obj,list):
  for i,v in enumerate(obj):walk(v,f"{path}[{i}]",out)
def scan_file(path,profile):
 problems=[];doc=strict(path,problems)
 if doc is None:return {"file":str(path),"problems":problems,"canonical":0,"aliases":{},"unmapped":[]}
 vals=[];walk(doc,"",vals)
 canonical=0;aliases={};unmapped=[];actions=[]
 lower={x.lower():x for x in profile["canonical_tokens"]}
 for p,v in vals:
  if v in profile["canonical_tokens"]:canonical+=1
  elif v in profile["aliases"]:
   aliases[v]=aliases.get(v,0)+1;actions.append({"path":p,"from":v,"to":profile["aliases"][v],"action":"report_only_canonicalize"})
  elif v.lower() in lower:
   unmapped.append({"path":p,"token":v,"reason":"case drift"});actions.append({"path":p,"from":v,"to":lower[v.lower()],"action":"report_only_case_canonicalize"})
  else:unmapped.append({"path":p,"token":v,"reason":"unmapped token"})
 return {"file":str(path),"problems":problems,"canonical":canonical,"aliases":aliases,"unmapped":unmapped,"migration_actions":actions,"status_tokens":len(vals)}
def validate(profile_path):
 problems=[];doc=strict(profile_path,problems)
 if doc is not None:problems.extend(validate_profile(doc))
 return {"schema":RESULT,"outcome":"verified" if not problems else "not_established","problems":problems,"boundary":"canonicalization profile structure only; aliases never semantic equivalence, correctness, adequacy, approval, operational success, or outcome-quality evidence"}
def main():
 ap=argparse.ArgumentParser();ap.add_argument("profile",type=Path);ap.add_argument("--scan",type=Path);a=ap.parse_args()
 result=validate(a.profile)
 if a.scan:
  prof=strict(a.profile,[])
  scan=scan_file(a.scan,prof or {"canonical_tokens":sorted(CANONICAL),"aliases":ALIASES})
  result["scan"]=scan
  if scan["problems"] or scan["unmapped"]:result["outcome"]="not_established"
 print(json.dumps(result,ensure_ascii=False,sort_keys=True));return 1 if result["problems"] or result.get("scan",{}).get("unmapped") else 0
if __name__=="__main__":sys.exit(main())
