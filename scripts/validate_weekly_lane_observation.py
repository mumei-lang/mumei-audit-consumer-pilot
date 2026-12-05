#!/usr/bin/env python3
"""Fail-closed validator for weekly-lane observation evidence."""
import argparse, hashlib, json
from pathlib import Path

CLASSES={"observed_success","observed_lane_failure","infrastructure_failure","not_established","not_applicable"}
PRE_KEYS={"schema","observation_id","lanes","scoring_rubric_version","allowed_sources","fail_closed_conditions","observer_actor_type","independence_boundary","created_at"}
SCORING_KEYS={"schema","observation_id","lane_results","scored_at","scoring_rubric_version"}
LANE_KEYS={"lane","classification","evidence_references","rationale"}
MANIFEST_KEYS={"schema","observation_id","captured_at","files"}
FILE_KEYS={"path","sha256","byte_count"}

def load(p,problems,label):
    try: return json.loads(p.read_text())
    except Exception as e: problems.append(f"{label}: unreadable json"); return None

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest(),p.stat().st_size

def exact(obj,keys,label,problems):
    if not isinstance(obj,dict): problems.append(f"{label}: object required"); return False
    if set(obj)!=keys: problems.append(f"{label}: exact keys violation"); return False
    return True

def validate(root:Path):
    problems=[]; inventory={}
    pre=load(root/"pre-registration.json",problems,"pre-registration")
    scoring=load(root/"scoring.json",problems,"scoring")
    manifest=load(root/"capture-manifest.json",problems,"capture-manifest")
    if exact(pre,PRE_KEYS,"pre-registration",problems):
        if pre["schema"]!="mumei-audit-consumer-pilot.weekly-observation-pre-registration/v0": problems.append("pre-registration schema mismatch")
        if not isinstance(pre["lanes"],list) or not pre["lanes"]: problems.append("pre-registration lanes: non-empty list required")
    if exact(scoring,SCORING_KEYS,"scoring",problems):
        if scoring["schema"]!="mumei-audit-consumer-pilot.weekly-observation-scoring/v0": problems.append("scoring schema mismatch")
        if not isinstance(scoring["lane_results"],list) or not scoring["lane_results"]: problems.append("lane_results: non-empty list required")
        else:
            for i,lane in enumerate(scoring["lane_results"]):
                if exact(lane,LANE_KEYS,f"lane_results[{i}]",problems):
                    if lane["classification"] not in CLASSES: problems.append(f"lane_results[{i}]: unknown classification")
                    if not isinstance(lane["evidence_references"],list): problems.append(f"lane_results[{i}]: evidence_references list required")
    if exact(manifest,MANIFEST_KEYS,"capture-manifest",problems):
        if manifest["schema"]!="mumei-audit-consumer-pilot.weekly-observation-capture/v0": problems.append("capture schema mismatch")
        if not isinstance(manifest["files"],list) or not manifest["files"]: problems.append("manifest files: non-empty list required")
        else:
            names=[]
            for i,f in enumerate(manifest["files"]):
                if exact(f,FILE_KEYS,f"files[{i}]",problems):
                    rel=f["path"]; names.append(rel)
                    target=(root/rel).resolve()
                    if target != target or ".." in Path(rel).parts or not target.is_file(): problems.append(f"files[{i}]: missing or unsafe path")
                    else:
                        h,n=digest(target)
                        if h!=f["sha256"] or n!=f["byte_count"]: problems.append(f"files[{i}]: digest or byte count mismatch")
            inventory["manifested_files"]=len(names)
            for required in ["pre-registration.json","capture-manifest.json","scoring.json"]:
                if required not in names: problems.append(f"manifest missing {required}")
    if isinstance(pre,dict) and isinstance(scoring,dict) and pre.get("observation_id")!=scoring.get("observation_id"): problems.append("observation id mismatch")
    if isinstance(manifest,dict) and isinstance(scoring,dict) and manifest.get("observation_id")!=scoring.get("observation_id"): problems.append("manifest/scoring observation id mismatch")
    return {"schema":"mumei-audit-consumer-pilot.weekly-observation-validation/v0","outcome":"verified" if not problems else "not_established","problems":problems,"inventory":inventory,"boundary":"observation artifact structure only; never lane correctness, reliability, adequacy, detection, or operational success evidence"}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("root",type=Path); a=ap.parse_args()
    print(json.dumps(validate(a.root),sort_keys=True))

if __name__=="__main__": main()
