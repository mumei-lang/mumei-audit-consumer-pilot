#!/usr/bin/env python3
"""Validate adoption-noise gates before an established judgement is emitted."""
import argparse,json
from pathlib import Path
TOP={"schema","subject_id","hard_failures","environment","normalization","population","actor_partition","artifact_freshness"}
ENV={"pinned_inputs_closed","pinned_runtime_closed","negative_control_available","mismatch_environment_only"}
NORM={"audited","residual_classes"}
POP={"lineage_joined","refusal_accounting_version_match","witness_schema_version_match","cohort_preserving"}
ACTOR={"independent_human_partition_required","independent_human_partition_present"}
ALLOWED_RESIDUAL={"semantic-outcome-difference","transcript-payload-difference","envelope-or-budget-difference","consumer-normalization-artifact"}

def exact(obj,keys,label,problems):
    if not isinstance(obj,dict) or set(obj)!=keys:
        problems.append(f"{label}: exact keys violation"); return False
    return True

def validate(doc):
    problems=[]
    if not exact(doc,TOP,"root",problems): return result("not_established",problems)
    if doc["schema"]!="mumei-audit-consumer-pilot.adoption-noise-gate-input/v0": problems.append("schema mismatch")
    if not isinstance(doc["hard_failures"],list): problems.append("hard_failures: list required")
    for name,keys in [("environment",ENV),("normalization",NORM),("population",POP),("actor_partition",ACTOR)]:
        exact(doc.get(name),keys,name,problems)
    if problems: return result("not_established",problems)
    if doc["hard_failures"]: return result("not_established",["hard fail-closed condition present"])
    if not isinstance(doc["artifact_freshness"],bool): return result("not_established",["artifact_freshness: boolean required"])
    if not doc["artifact_freshness"]: return result("not_established",["artifact is not fresh for this execution"])
    actor=doc["actor_partition"]
    if actor["independent_human_partition_required"] and not actor["independent_human_partition_present"]:
        return result("not-measurable",["independent human reviewer partition absent"])
    env=doc["environment"]
    if not (env["pinned_inputs_closed"] and env["pinned_runtime_closed"]):
        return result("not_established",["pinned input/runtime closure absent"])
    if env["mismatch_environment_only"] and not env["negative_control_available"]:
        return result("not_established",["environment-only mismatch lacks negative-control evidence"])
    norm=doc["normalization"]
    if not norm["audited"]: return result("not_established",["normalization audit absent"])
    bad=[x for x in norm["residual_classes"] if x not in ALLOWED_RESIDUAL]
    if bad: return result("not_established",[f"unknown residual classes: {bad}"])
    if "semantic-outcome-difference" in norm["residual_classes"]:
        return result("not_established",["semantic outcome difference is outside adoption noise exclusion"])
    pop=doc["population"]
    missing=[k for k,v in pop.items() if k in POP and v is not True]
    if missing: return result("not_established",[f"population gate incomplete: {missing}"])
    return result("established",[])

def result(decision,problems):
    return {"schema":"mumei-audit-consumer-pilot.adoption-noise-gate-result/v0","decision":decision,"problems":problems,"boundary":"noise-gate process decision only; never correctness, adequacy, approval, productivity, detection, resolution, separation, semantic equivalence, or adoption success evidence"}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("input",type=Path); a=ap.parse_args()
    print(json.dumps(validate(json.loads(a.input.read_text())),sort_keys=True))
if __name__=="__main__": main()
