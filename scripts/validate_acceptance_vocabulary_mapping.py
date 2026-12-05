#!/usr/bin/env python3
"""Fail-closed validator for acceptance-vocabulary mapping profiles."""
import argparse, json
from pathlib import Path

SCHEMA="mumei-audit-consumer-pilot.acceptance-vocabulary-mapping/v0"
TOP_KEYS={"schema","profile_version","created_at","source_design","boundary","consumer_tokens","mumei_demo_tokens","mapping_entries","unmapped_mumei_demo_tokens"}
ENTRY_KEYS={"consumer_token","mumei_demo_token","mapping_safety","comparison_dimension","semantic_equivalence","notes"}
UNMAPPED_KEYS={"mumei_demo_token","reason"}
DEMO_TOKENS={"PASS","REJECTED","CERTIFIED","SKIPPED","FAIL"}
SAFETY={"conditional","partial","not_safe_as_is","no_direct_mapping"}

def strict_json(path,problems):
    def pairs_hook(pairs):
        obj={}
        for key,value in pairs:
            if key in obj: raise ValueError(f"duplicate key {key}")
            obj[key]=value
        return obj
    try: return json.loads(path.read_text(),object_pairs_hook=pairs_hook)
    except Exception as exc:
        problems.append(f"profile unreadable strict json: {exc.__class__.__name__}")
        return None

def exact(obj,keys,label,problems):
    if not isinstance(obj,dict): problems.append(f"{label}: object required"); return False
    if set(obj)!=keys: problems.append(f"{label}: exact keys violation"); return False
    return True

def token_list(value,label,problems):
    if not isinstance(value,list) or not value or any(not isinstance(x,str) or not x for x in value) or len(set(value))!=len(value):
        problems.append(f"{label}: unique non-empty string list required")
        return []
    return value

def validate_profile(profile):
    problems=[]
    if not exact(profile,TOP_KEYS,"profile",problems): return problems
    if profile["schema"]!=SCHEMA: problems.append("schema mismatch")
    if profile["profile_version"]!="v0": problems.append("profile_version must be v0")
    if not isinstance(profile["created_at"],str) or not profile["created_at"].endswith("Z"): problems.append("created_at must be UTC ISO text")
    if not isinstance(profile["source_design"],str) or not profile["source_design"].startswith("docs/analysis/"): problems.append("source_design must be docs/analysis path")
    boundary=profile["boundary"]
    if not isinstance(boundary,str) or "not semantically equivalent" not in boundary or "correctness" not in boundary: problems.append("boundary must state non-equivalence and no correctness evidence")
    consumer=token_list(profile["consumer_tokens"],"consumer_tokens",problems)
    demo=token_list(profile["mumei_demo_tokens"],"mumei_demo_tokens",problems)
    if demo and set(demo)!=DEMO_TOKENS: problems.append("mumei_demo_tokens closed set mismatch")
    entries=profile["mapping_entries"]
    if not isinstance(entries,list) or not entries: problems.append("mapping_entries: non-empty list required"); entries=[]
    seen=set()
    for i,entry in enumerate(entries):
        label=f"mapping_entries[{i}]"
        if not exact(entry,ENTRY_KEYS,label,problems): continue
        token=entry["consumer_token"]
        if token not in consumer: problems.append(f"{label}: consumer token not inventoried")
        if token in seen: problems.append(f"{label}: duplicate consumer token")
        seen.add(token)
        target=entry["mumei_demo_token"]
        if target is not None and target not in DEMO_TOKENS: problems.append(f"{label}: unknown mumei-demo token")
        if target in {"REJECTED","CERTIFIED"}: problems.append(f"{label}: REJECTED/CERTIFIED have no direct consumer analogue")
        if entry["mapping_safety"] not in SAFETY: problems.append(f"{label}: unknown mapping_safety")
        if entry["semantic_equivalence"] is not False: problems.append(f"{label}: semantic_equivalence must be false")
        if not isinstance(entry["comparison_dimension"],str) or not entry["comparison_dimension"]: problems.append(f"{label}: comparison_dimension required")
        if not isinstance(entry["notes"],str) or not entry["notes"]: problems.append(f"{label}: notes required")
    if consumer and seen!=set(consumer): problems.append("mapping_entries must cover each inventoried consumer token exactly once")
    unmapped=profile["unmapped_mumei_demo_tokens"]
    if not isinstance(unmapped,list): problems.append("unmapped_mumei_demo_tokens: list required")
    else:
        required=DEMO_TOKENS-{e.get("mumei_demo_token") for e in entries if isinstance(e,dict)}
        explained=set()
        for i,item in enumerate(unmapped):
            label=f"unmapped_mumei_demo_tokens[{i}]"
            if not exact(item,UNMAPPED_KEYS,label,problems): continue
            if item["mumei_demo_token"] not in DEMO_TOKENS: problems.append(f"{label}: unknown mumei-demo token")
            explained.add(item["mumei_demo_token"])
            if not isinstance(item["reason"],str) or not item["reason"]: problems.append(f"{label}: reason required")
        if explained!=required: problems.append("unmapped mumei-demo token explanation set mismatch")
    return problems

def validate(path:Path):
    problems=[]
    profile=strict_json(path,problems)
    if profile is not None: problems.extend(validate_profile(profile))
    return {"schema":"mumei-audit-consumer-pilot.acceptance-vocabulary-mapping-validation/v0","outcome":"verified" if not problems else "not_established","problems":problems,"boundary":"mapping profile structure only; never semantic equivalence, correctness, adequacy, approval, operational success, or outcome-quality evidence"}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("profile",type=Path); a=ap.parse_args()
    print(json.dumps(validate(a.profile),sort_keys=True))
    return 1 if validate(a.profile)["problems"] else 0
if __name__=="__main__": raise SystemExit(main())
