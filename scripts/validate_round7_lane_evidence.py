#!/usr/bin/env python3
"""Fail-closed synthetic round-7 split-lane evidence validator.

This is a consumer-preparation profile for synthetic fixtures. It is not a final
producer schema and does not consume real round-7 outcome artifacts.
"""
import argparse, json
from pathlib import Path

PLAN_SCHEMA="mumei-audit-consumer-pilot.round7-lane-plan/v0"
MANIFEST_SCHEMA="mumei-audit-consumer-pilot.round7-lane-manifest/v0"
REPORT_SCHEMA="mumei-audit-consumer-pilot.round7-lane-report/v0"
OUT_SCHEMA="mumei-audit-consumer-pilot.round7-lane-validation/v0"
LANES={"protection","measurement"}
LABELS={"protection":"instruction_compliance","measurement":"natural_tendency"}
STATUSES={"adopted","generation_refused"}
PLAN_KEYS={"schema","lanes","rows"}
PLAN_LANE_KEYS={"lane_id","measurement_label","guidance_sha256","row_count"}
PLAN_ROW_KEYS={"lane_id","row_id"}
MANIFEST_KEYS={"schema","rows"}
MANIFEST_ROW_KEYS={"lane_id","row_id","status","candidate_sha256"}
REPORT_KEYS={"schema","lane_results","pooled_estimand"}
REPORT_LANE_KEYS={"lane_id","measurement_label","adopted_count","generation_refused_count","measured_count","denominator","tier_counts"}
POOL_KEYS={"pre_registered","label"}

def strict_json(path,problems,label):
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

def sha64(value): return isinstance(value,str) and len(value)==64 and all(c in "0123456789abcdef" for c in value)
def nonnegative_int(value): return isinstance(value,int) and not isinstance(value,bool) and value>=0

def validate(root:Path):
    problems=[]; inventory={"planned_rows":0,"manifest_rows":0}
    plan=strict_json(root/"lane-plan.json",problems,"lane-plan")
    manifest=strict_json(root/"lane-manifest.json",problems,"lane-manifest")
    report=strict_json(root/"lane-report.json",problems,"lane-report")
    plan_rows=set(); lane_rows={lane:set() for lane in LANES}; lane_meta={}
    if isinstance(plan,dict) and exact(plan,PLAN_KEYS,"lane-plan",problems):
        if plan["schema"]!=PLAN_SCHEMA: problems.append("lane-plan schema mismatch")
        if not isinstance(plan["lanes"],list) or len(plan["lanes"])!=2: problems.append("lane-plan lanes must contain exactly two lanes")
        else:
            seen=set()
            for i,lane in enumerate(plan["lanes"]):
                label=f"lane-plan lanes[{i}]"
                if not exact(lane,PLAN_LANE_KEYS,label,problems): continue
                lane_id=lane["lane_id"]
                if lane_id not in LANES: problems.append(f"{label}: unknown lane_id")
                if lane_id in seen: problems.append(f"{label}: duplicate lane_id")
                seen.add(lane_id)
                expected=LABELS.get(lane_id)
                if lane["measurement_label"]!=expected: problems.append(f"{label}: measurement_label does not match lane construct")
                if not sha64(lane["guidance_sha256"]): problems.append(f"{label}: guidance digest malformed")
                if not nonnegative_int(lane["row_count"]) or lane["row_count"]==0: problems.append(f"{label}: row_count must be positive integer")
                lane_meta[lane_id]=lane
            if seen!=LANES: problems.append("lane-plan must contain protection and measurement exactly once")
        if not isinstance(plan["rows"],list) or not plan["rows"]: problems.append("lane-plan rows: non-empty list required")
        else:
            seen_rows=set()
            for i,row in enumerate(plan["rows"]):
                label=f"lane-plan rows[{i}]"
                if not exact(row,PLAN_ROW_KEYS,label,problems): continue
                lane_id=row["lane_id"]
                if lane_id not in LANES: problems.append(f"{label}: unknown lane_id"); continue
                if not isinstance(row["row_id"],str) or "/" not in row["row_id"]: problems.append(f"{label}: row_id malformed"); continue
                key=(lane_id,row["row_id"])
                if key in seen_rows: problems.append(f"{label}: duplicate lane-qualified row")
                seen_rows.add(key); plan_rows.add(key); lane_rows.setdefault(lane_id,set()).add(row["row_id"])
            inventory["planned_rows"]=len(plan_rows)
            for lane_id,lane in lane_meta.items():
                if len(lane_rows.get(lane_id,set()))!=lane["row_count"]: problems.append(f"lane-plan {lane_id}: row_count does not match rows")
    manifest_rows=set(); counts={lane:{"adopted":0,"generation_refused":0} for lane in LANES}
    if isinstance(manifest,dict) and exact(manifest,MANIFEST_KEYS,"lane-manifest",problems):
        if manifest["schema"]!=MANIFEST_SCHEMA: problems.append("lane-manifest schema mismatch")
        if not isinstance(manifest["rows"],list): problems.append("lane-manifest rows: list required")
        else:
            for i,row in enumerate(manifest["rows"]):
                label=f"lane-manifest rows[{i}]"
                if not exact(row,MANIFEST_ROW_KEYS,label,problems): continue
                lane_id=row["lane_id"]
                if lane_id not in LANES: problems.append(f"{label}: unknown lane_id"); continue
                key=(lane_id,row["row_id"])
                if key in manifest_rows: problems.append(f"{label}: duplicate lane-qualified row")
                manifest_rows.add(key)
                if plan_rows and key not in plan_rows: problems.append(f"{label}: row outside frozen plan")
                status=row["status"]
                if status not in STATUSES: problems.append(f"{label}: unknown generation status")
                else: counts[lane_id][status]+=1
                if status=="adopted" and not sha64(row["candidate_sha256"]): problems.append(f"{label}: adopted row requires candidate digest")
                if status=="generation_refused" and row["candidate_sha256"] is not None: problems.append(f"{label}: refused row must not carry candidate digest")
            inventory["manifest_rows"]=len(manifest_rows)
            if plan_rows and manifest_rows!=plan_rows:
                missing=plan_rows-manifest_rows; extra=manifest_rows-plan_rows
                problems.append(f"exact coverage mismatch: missing={len(missing)} extra={len(extra)}")
    if isinstance(report,dict) and exact(report,REPORT_KEYS,"lane-report",problems):
        if report["schema"]!=REPORT_SCHEMA: problems.append("lane-report schema mismatch")
        pooled=report["pooled_estimand"]
        if pooled is not None:
            if not exact(pooled,POOL_KEYS,"pooled_estimand",problems): pass
            elif pooled["pre_registered"] is not True or not isinstance(pooled["label"],str) or not pooled["label"]: problems.append("pooled estimand present without explicit pre-registration")
        results=report["lane_results"]
        if not isinstance(results,list) or len(results)!=2: problems.append("lane-report lane_results must contain exactly two lane sections")
        else:
            seen=set()
            for i,result in enumerate(results):
                label=f"lane-report lane_results[{i}]"
                if not exact(result,REPORT_LANE_KEYS,label,problems): continue
                lane_id=result["lane_id"]
                if lane_id not in LANES: problems.append(f"{label}: unknown lane_id"); continue
                if lane_id in seen: problems.append(f"{label}: duplicate lane section")
                seen.add(lane_id)
                if lane_id in lane_meta and result["measurement_label"]!=lane_meta[lane_id]["measurement_label"]: problems.append(f"{label}: measurement label does not match frozen plan")
                for field in ("adopted_count","generation_refused_count","measured_count","denominator"):
                    if not nonnegative_int(result[field]): problems.append(f"{label}: {field} must be non-negative integer")
                if not isinstance(result["tier_counts"],dict): problems.append(f"{label}: tier_counts object required")
                elif any(not isinstance(k,str) or not nonnegative_int(v) for k,v in result["tier_counts"].items()): problems.append(f"{label}: tier_counts values must be non-negative integers")
                if lane_id in lane_meta and result["denominator"]!=lane_meta[lane_id]["row_count"]: problems.append(f"{label}: denominator does not match lane-local frozen plan")
                if result["adopted_count"]!=counts[lane_id]["adopted"] or result["generation_refused_count"]!=counts[lane_id]["generation_refused"]: problems.append(f"{label}: counts do not match lane-local manifest")
                if result["measured_count"]>result["adopted_count"]: problems.append(f"{label}: measured_count exceeds adopted_count")
            if seen!=LANES: problems.append("lane-report must contain protection and measurement exactly once")
    return {"schema":OUT_SCHEMA,"outcome":"verified" if not problems else "not_established","problems":problems,"inventory":inventory,"boundary":"synthetic lane validation structure only; never correctness, adequacy, approval, semantic equivalence, copy intent, defect absence, resolution truth, productivity, or outcome-quality evidence"}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("root",type=Path); a=ap.parse_args()
    print(json.dumps(validate(a.root),sort_keys=True))
if __name__=="__main__": main()
