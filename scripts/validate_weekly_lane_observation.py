#!/usr/bin/env python3
"""Fail-closed validator for weekly-lane observation evidence."""
import argparse, hashlib, json, os
from datetime import datetime
from pathlib import Path

try:
    import evidence_containment as ec
except ImportError:
    import sys as _sysc
    _sysc.path.insert(0, str(Path(__file__).resolve().parent))
    import evidence_containment as ec

# Exact pre-migration validator digest accepted as a machinery-version binding
# for historical captures: the pinned evidence was genuinely captured and
# validated with that script version, so the binding remains truthful. This is
# not a proof of current verifier bytes; unknown or arbitrary digests fail.
HISTORICAL_VALIDATION_DIGESTS = {'7d96d466054e41dd1501926da056c784eb4c02f392f19713a6bf8b4862c1fe1b'}

CLASSES={"observed_success","observed_lane_failure","infrastructure_failure","not_established","not_applicable"}
PRE_KEYS={"schema","observation_id","lanes","scoring_rubric_version","allowed_sources","fail_closed_conditions","observer_actor_type","independence_boundary","created_at","target_repository","workflow_path","scheduled_window_start","scheduled_window_end"}
PRE_V1_EXTRA_KEYS={"run_id","capture_root","capture_script_sha256","validation_script_sha256"}
PRE_V1_KEYS=PRE_KEYS|PRE_V1_EXTRA_KEYS
SCORING_KEYS={"schema","observation_id","lane_results","scored_at","scoring_rubric_version"}
LANE_KEYS={"lane","classification","evidence_references","rationale"}
MANIFEST_KEYS={"schema","observation_id","captured_at","files"}
FILE_KEYS={"path","sha256","byte_count"}
ARTIFACT_INVENTORY_KEYS={"artifacts","note"}
ARTIFACT_BASE_KEYS={"id","name","size_in_bytes","expired"}
LOG_CAPTURE_KEYS={"schema","run_id","captured_at","sha256","byte_count"}
ZIP_INVENTORY_KEYS={"schema","artifact_path","classification","valid","problems","entries"}
ZIP_ENTRY_KEYS={"name","compressed_size","uncompressed_size","crc32","sha256","byte_count","problems"}
WORKFLOW_RUN_KEYS={"repository","run_id","workflow_id","run_number","run_attempt","name","path","head_sha","event","status","conclusion","created_at","updated_at","html_url"}
REQUIRED_CAPTURE_FILES={"pre-registration.json","scoring.json","workflow-run.json","jobs.json","artifact-inventory.json","workflow.yml","logs.zip","logs-capture.json"}

def load(p,problems,label):
    try: return json.loads(p.read_text())
    except Exception: problems.append(f"{label}: unreadable json"); return None

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest(),p.stat().st_size

def exact(obj,keys,label,problems):
    if not isinstance(obj,dict): problems.append(f"{label}: object required"); return False
    if set(obj)!=keys: problems.append(f"{label}: exact keys violation"); return False
    return True

def parse_time(value):
    if not isinstance(value,str): return None
    try:
        parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
    except ValueError: return None
    return parsed if parsed.tzinfo is not None else None

def is_hex64(value):
    return isinstance(value,str) and len(value)==64 and all(c in "0123456789abcdef" for c in value)

def script_digest(repo_root:Path,rel):
    p=repo_root/rel
    if not p.is_file(): return None
    return hashlib.sha256(p.read_bytes()).hexdigest()

def validate(root:Path,repo_root:Path|None=None,pre_scoring:bool=False):
    problems=[]; inventory={}
    if ec.bundle_entry_gate(root,"weekly observation capture",problems):
        inventory["pre_scoring"]=pre_scoring
        return {"schema":"mumei-audit-consumer-pilot.weekly-observation-validation/v0","outcome":"not_established","problems":problems,"inventory":inventory,"boundary":"observation artifact structure only; never lane correctness, reliability, adequacy, detection, or operational success evidence"}
    pre=load(root/"pre-registration.json",problems,"pre-registration")
    scoring_path=root/"scoring.json"
    scoring_absent_for_prevalidation=pre_scoring and not scoring_path.is_file()
    if scoring_absent_for_prevalidation:
        scoring=None
    else:
        scoring=load(scoring_path,problems,"scoring")
    manifest=load(root/"capture-manifest.json",problems,"capture-manifest")
    workflow_run=load(root/"workflow-run.json",problems,"workflow-run")
    artifact_inventory=load(root/"artifact-inventory.json",problems,"artifact-inventory")
    pre_version=None
    if isinstance(pre,dict):
        if pre.get("schema")=="mumei-audit-consumer-pilot.weekly-observation-pre-registration/v0":
            pre_version="v0"; pre_keys=PRE_KEYS
        elif pre.get("schema")=="mumei-audit-consumer-pilot.weekly-observation-pre-registration/v1":
            pre_version="v1"; pre_keys=PRE_V1_KEYS
        else:
            pre_keys=PRE_KEYS
    else:
        pre_keys=PRE_KEYS
    if exact(pre,pre_keys,"pre-registration",problems):
        if pre_version not in {"v0","v1"}: problems.append("pre-registration schema mismatch")
        if not isinstance(pre["lanes"],list) or not pre["lanes"]: problems.append("pre-registration lanes: non-empty list required")
        if not isinstance(pre["target_repository"],str) or "/" not in pre["target_repository"]: problems.append("pre-registration target_repository malformed")
        if not isinstance(pre["workflow_path"],str) or not pre["workflow_path"].startswith(".github/workflows/"): problems.append("pre-registration workflow_path malformed")
        start=parse_time(pre["scheduled_window_start"]); end=parse_time(pre["scheduled_window_end"])
        if start is None or end is None or end<=start: problems.append("pre-registration scheduled window malformed")
        if pre_version=="v1":
            if not isinstance(pre["run_id"],int) or pre["run_id"]<=0: problems.append("pre-registration run_id malformed")
            capture_rel=pre["capture_root"].rstrip("/") if isinstance(pre["capture_root"],str) else ""
            if not capture_rel or Path(capture_rel).is_absolute() or ".." in Path(capture_rel).parts: problems.append("pre-registration capture_root unsafe")
            if not is_hex64(pre["capture_script_sha256"]) or not is_hex64(pre["validation_script_sha256"]): problems.append("pre-registration script digest malformed")
            if repo_root is None:
                problems.append("v1 pre-registration requires repository root binding")
            elif capture_rel:
                if os.path.abspath(repo_root/capture_rel)!=os.path.abspath(root): problems.append("pre-registration capture_root does not match capture directory")
                cap=script_digest(repo_root,"scripts/capture_weekly_lane_observation.py")
                val=script_digest(repo_root,"scripts/validate_weekly_lane_observation.py")
                if cap!=pre["capture_script_sha256"]: problems.append("capture script digest mismatch")
                if val!=pre["validation_script_sha256"] and pre["validation_script_sha256"] not in HISTORICAL_VALIDATION_DIGESTS: problems.append("validation script digest mismatch")
    if not scoring_absent_for_prevalidation and exact(scoring,SCORING_KEYS,"scoring",problems):
        if scoring["schema"]!="mumei-audit-consumer-pilot.weekly-observation-scoring/v0": problems.append("scoring schema mismatch")
        if not isinstance(scoring["lane_results"],list) or not scoring["lane_results"]: problems.append("lane_results: non-empty list required")
        else:
            for i,lane in enumerate(scoring["lane_results"]):
                if exact(lane,LANE_KEYS,f"lane_results[{i}]",problems):
                    if lane["classification"] not in CLASSES: problems.append(f"lane_results[{i}]: unknown classification")
                    if not isinstance(lane["evidence_references"],list): problems.append(f"lane_results[{i}]: evidence_references list required")
    if exact(workflow_run,WORKFLOW_RUN_KEYS,"workflow-run",problems):
        if workflow_run["event"]!="schedule": problems.append("workflow-run event is not schedule")
        if workflow_run["status"]!="completed": problems.append("workflow-run is not completed")
        created=parse_time(workflow_run["created_at"])
        if created is None: problems.append("workflow-run created_at malformed")
        if isinstance(pre,dict):
            if workflow_run.get("repository")!=pre.get("target_repository"): problems.append("workflow-run repository does not match pre-registration")
            if workflow_run.get("path")!=pre.get("workflow_path"): problems.append("workflow-run workflow path does not match pre-registration")
            start=parse_time(pre.get("scheduled_window_start")); end=parse_time(pre.get("scheduled_window_end"))
            if created is not None and start is not None and end is not None and not (start<=created<end): problems.append("workflow-run created outside pre-registered schedule window")
            if pre.get("schema")=="mumei-audit-consumer-pilot.weekly-observation-pre-registration/v1" and workflow_run.get("run_id")!=pre.get("run_id"): problems.append("workflow-run run_id does not match pre-registration")
    logs_capture=load(root/"logs-capture.json",problems,"logs-capture")
    if exact(logs_capture,LOG_CAPTURE_KEYS,"logs-capture",problems):
        if logs_capture["schema"]!="mumei-audit-consumer-pilot.weekly-log-capture/v0": problems.append("logs-capture schema mismatch")
        lp=root/"logs.zip"
        if not lp.is_file(): problems.append("logs.zip missing")
        else:
            h,n=digest(lp)
            if h!=logs_capture["sha256"] or n!=logs_capture["byte_count"]: problems.append("logs.zip digest or byte count mismatch")
        if isinstance(workflow_run,dict) and logs_capture.get("run_id")!=workflow_run.get("run_id"): problems.append("logs-capture run_id mismatch")
    if exact(artifact_inventory,ARTIFACT_INVENTORY_KEYS,"artifact-inventory",problems):
        if not isinstance(artifact_inventory["artifacts"],list): problems.append("artifact-inventory artifacts: list required")
        else:
            for i,a in enumerate(artifact_inventory["artifacts"]):
                label=f"artifacts[{i}]"
                if not isinstance(a,dict) or not ARTIFACT_BASE_KEYS.issubset(a.keys()): problems.append(f"{label}: artifact keys violation"); continue
                extra=set(a)-ARTIFACT_BASE_KEYS
                if a.get("expired"):
                    if extra: problems.append(f"{label}: expired artifact has unexpected fields")
                    continue
                if "download_error" in extra:
                    problems.append(f"{label}: non-expired artifact is not digest-pinned"); continue
                if extra!={"path","sha256","byte_count","inventory_path"}: problems.append(f"{label}: non-expired artifact digest fields required"); continue
                rel=a["path"]
                if not isinstance(rel,str) or Path(rel).is_absolute() or ".." in Path(rel).parts: problems.append(f"{label}: unsafe artifact path"); continue
                rp=ec.pin_read_problems(root,rel)
                if rp: problems.extend(f"{label}: {m}" for m in rp); continue
                target=root/rel
                if not target.is_file(): problems.append(f"{label}: artifact bytes missing"); continue
                h,n=digest(target)
                if h!=a["sha256"] or n!=a["byte_count"]: problems.append(f"{label}: artifact digest or byte count mismatch")
                invrel=a.get("inventory_path","")
                irp=ec.pin_read_problems(root,invrel) if isinstance(invrel,str) else [f"{label}: inventory path is not a string"]
                if irp: problems.extend(irp); continue
                zinv=load(root/invrel,problems,f"{label}.inventory")
                if exact(zinv,ZIP_INVENTORY_KEYS,f"{label}.inventory",problems):
                    if zinv["schema"]!="mumei-audit-consumer-pilot.weekly-artifact-zip-inventory/v0": problems.append(f"{label}.inventory schema mismatch")
                    if zinv["artifact_path"]!=rel or zinv["classification"]!="structural_inventory_only": problems.append(f"{label}.inventory binding mismatch")
                    if zinv["valid"] is not True or zinv["problems"]!=[]: problems.append(f"{label}.inventory structural rejection")
                    if not isinstance(zinv["entries"],list): problems.append(f"{label}.inventory entries malformed")
                    else:
                        for j,e in enumerate(zinv["entries"]):
                            if not isinstance(e,dict) or set(e)!=ZIP_ENTRY_KEYS: problems.append(f"{label}.inventory entries[{j}] exact keys violation")
    if exact(manifest,MANIFEST_KEYS,"capture-manifest",problems):
        if manifest["schema"]!="mumei-audit-consumer-pilot.weekly-observation-capture/v0": problems.append("capture schema mismatch")
        if not isinstance(manifest["files"],list) or not manifest["files"]: problems.append("manifest files: non-empty list required")
        else:
            names=[]
            for i,f in enumerate(manifest["files"]):
                if exact(f,FILE_KEYS,f"files[{i}]",problems):
                    rel=f["path"]; names.append(rel)
                    if not isinstance(rel,str) or Path(rel).is_absolute() or ".." in Path(rel).parts:
                        problems.append(f"files[{i}]: missing or unsafe path"); continue
                    rp=ec.pin_read_problems(root,rel)
                    if rp: problems.extend(f"files[{i}]: {m}" for m in rp); continue
                    target=root/rel
                    if not target.is_file(): problems.append(f"files[{i}]: missing or unsafe path"); continue
                    h,n=digest(target)
                    if h!=f["sha256"] or n!=f["byte_count"]: problems.append(f"files[{i}]: digest or byte count mismatch")
            inventory["manifested_files"]=len(names)
            required_files=REQUIRED_CAPTURE_FILES-{"scoring.json"} if pre_scoring else REQUIRED_CAPTURE_FILES
            for required in sorted(required_files):
                if required not in names: problems.append(f"manifest missing {required}")
    if isinstance(pre,dict) and isinstance(manifest,dict) and pre.get("observation_id")!=manifest.get("observation_id"): problems.append("pre-registration/manifest observation id mismatch")
    if isinstance(pre,dict) and isinstance(scoring,dict) and pre.get("observation_id")!=scoring.get("observation_id"): problems.append("observation id mismatch")
    if isinstance(manifest,dict) and isinstance(scoring,dict) and manifest.get("observation_id")!=scoring.get("observation_id"): problems.append("manifest/scoring observation id mismatch")
    inventory["pre_scoring"]=pre_scoring
    return {"schema":"mumei-audit-consumer-pilot.weekly-observation-validation/v0","outcome":"verified" if not problems else "not_established","problems":problems,"inventory":inventory,"boundary":"observation artifact structure only; never lane correctness, reliability, adequacy, detection, or operational success evidence"}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("repo_or_root",type=Path); ap.add_argument("capture_root",type=Path,nargs="?"); ap.add_argument("--pre-scoring",action="store_true"); a=ap.parse_args()
    if a.capture_root is None:
        print(json.dumps(validate(a.repo_or_root,pre_scoring=a.pre_scoring),sort_keys=True))
    else:
        print(json.dumps(validate(a.capture_root,a.repo_or_root,pre_scoring=a.pre_scoring),sort_keys=True))

if __name__=="__main__": main()
