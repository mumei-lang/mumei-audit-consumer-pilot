#!/usr/bin/env python3
"""Independent consumer re-check of iteration-2 generation evidence bytes."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

PIN_SCHEMA="mumei-audit-consumer-pilot.iteration2-generation-evidence-bundle/v0"
RESULT_SCHEMA="mumei-audit-consumer-pilot.iteration2-generation-evidence-recheck/v0"
POLICY_SCHEMA="mumei-demo.iteration2-generation-policy/v0"
EVIDENCE_SCHEMA="mumei-demo.iteration2-generation-evidence/v0"
CANDIDATE_MANIFEST_SCHEMA="mumei-demo.iteration2-candidate-manifest/v0"
BOUNDARY="independent consumer re-check of generation evidence byte integrity, schema exactness, digest chains, and forbidden-input declarations only — never LLM honesty, output quality, uniform-blind behavior, correctness, adequacy, approval, resolution, separation, detection, or semantic equivalence"
PRODUCER_REFERENCE_COMMIT="ef4dd96644692cde210a04eefb0259e8e6a8511b"
POLICY_LLM_BOUNDARY="live LLM output is untrusted draft bytes: model identity, prompt digests, and decode parameters pin what was declared, never the quality, honesty, or correctness of the output"
POLICY_UNIFORM_BLIND_DECLARATION="uniform-blind generation: no iteration-1 outcome knowledge is used for any row, including visible/training rows; visibility partitioning is trivially satisfied"
POLICY_COHORT_INDEPENDENCE_DECLARATION="candidates are generated per defect-row without consulting cohort assignment; assignment is a pure function of defect ids applied after generation completes"
EVIDENCE_TRUST_BOUNDARY="workspace manifest completeness, access log completeness, and declared timestamps are producer declarations, not machine-verified; digest chains verify byte integrity only; optional timestamped-commitment references are opaque here — their authenticity is never verified in this lane and presence is never a verified claim"
REQUIRED_FORBIDDEN=["iteration-1 outcome fields for any row","iteration-2 evaluation plan or cohort assignments","decision table contents or classification feedback","any prior measurement artifacts"]
REQUIRED_ALLOW=["original benchmark defect metadata","baseline contract text","reference port signatures","defect-agnostic strengthening principles"]
SECRET=re.compile(r"(?i)(token|secret|password|api[-_]?key|credential|bearer|authorization)")

def sha(b): return hashlib.sha256(b).hexdigest()
def issha(x): return isinstance(x,str) and len(x)==64 and all(c in "0123456789abcdef" for c in x)
def exact(obj,keys,path,problems):
    if not isinstance(obj,dict): problems.append(f"{path}: expected object"); return False
    if set(obj)!=keys: problems.append(f"{path}: exact keys violation — missing={sorted(keys-set(obj))} unexpected={sorted(set(obj)-keys)}"); return False
    return True
def unique_object(pairs):
    obj={}
    for key,value in pairs:
        if key in obj: raise ValueError(f"duplicate key {key!r}")
        obj[key]=value
    return obj

def parse(data,label,problems):
    try: return json.loads(data,object_pairs_hook=unique_object)
    except ValueError as e: problems.append(f"{label}: malformed strict JSON — {type(e).__name__}"); return None
def scan(obj,path,problems,floats=True):
    if isinstance(obj,dict):
        for k,v in obj.items():
            if isinstance(k,str) and SECRET.search(k): problems.append(f"{path}: secret-looking key prohibited")
            scan(v,f"{path}.{k}",problems,floats)
    elif isinstance(obj,list):
        for i,v in enumerate(obj): scan(v,f"{path}[{i}]",problems,floats)
    elif isinstance(obj,float) and floats: problems.append(f"{path}: floats prohibited")
    elif isinstance(obj,str) and len(obj)>20 and SECRET.search(obj): problems.append(f"{path}: secret-looking string value prohibited")
def keyname(k): return f"{k.get('id')}/run{k.get('run')}" if isinstance(k,dict) else ""
def valid_key(k): return isinstance(k,dict) and set(k)=={"id","run"} and isinstance(k.get("id"),str) and isinstance(k.get("run"),int) and not isinstance(k.get("run"),bool)

def validate_policy(p,problems):
    keys={"schema_version","policy_id","inputs_allowlist","forbidden_inputs","uniform_blind_declaration","cohort_independence_declaration","llm_identity","output_artifact_rule","candidate_artifact_format","llm_output_boundary"}
    if not exact(p,keys,"policy",problems): return
    if p["schema_version"]!=POLICY_SCHEMA: problems.append("policy.schema_version: unknown schema")
    if not isinstance(p["policy_id"],str) or not p["policy_id"]: problems.append("policy.policy_id: required")
    if p["inputs_allowlist"]!=REQUIRED_ALLOW: problems.append("policy.inputs_allowlist: must exactly equal required allowlist")
    if p["forbidden_inputs"]!=REQUIRED_FORBIDDEN: problems.append("policy.forbidden_inputs: must exactly equal required forbidden inputs")
    if p["uniform_blind_declaration"]!=POLICY_UNIFORM_BLIND_DECLARATION: problems.append("policy.uniform_blind_declaration: verbatim mismatch")
    if p["cohort_independence_declaration"]!=POLICY_COHORT_INDEPENDENCE_DECLARATION: problems.append("policy.cohort_independence_declaration: verbatim mismatch")
    llm=p["llm_identity"]
    if exact(llm,{"provider","model","prompt_template_sha256","decode_parameters"},"policy.llm_identity",problems):
        if not isinstance(llm["provider"],str) or not llm["provider"]: problems.append("policy.llm_identity.provider: required")
        if not isinstance(llm["model"],str) or not llm["model"]: problems.append("policy.llm_identity.model: required")
        if not issha(llm["prompt_template_sha256"]): problems.append("policy.llm_identity.prompt_template_sha256: malformed")
        if not isinstance(llm["decode_parameters"],dict) or not llm["decode_parameters"] or not all(isinstance(k,str) and isinstance(v,(str,int,bool)) and not isinstance(v,float) for k,v in llm["decode_parameters"].items()): problems.append("policy.llm_identity.decode_parameters: canonical scalar object required")
    rule=p["output_artifact_rule"]
    if exact(rule,{"artifact_format","digest_algorithm","per_row_artifacts"},"policy.output_artifact_rule",problems):
        if rule["artifact_format"]!="mumei-demo.iteration2-candidate/v1": problems.append("policy.output_artifact_rule.artifact_format: mismatch")
        if rule["digest_algorithm"]!="sha256": problems.append("policy.output_artifact_rule.digest_algorithm: must be sha256")
        if rule["per_row_artifacts"] is not True: problems.append("policy.output_artifact_rule.per_row_artifacts: must be true")
    if p["candidate_artifact_format"]!="mumei-demo.iteration2-candidate/v1": problems.append("policy.candidate_artifact_format: mismatch")
    if p["llm_output_boundary"]!=POLICY_LLM_BOUNDARY: problems.append("policy.llm_output_boundary: verbatim mismatch")
    scan(p,"policy",problems)

def validate_evidence(e,problems):
    keys={"schema_version","policy_document","workspace_manifest","access_log","completion_declaration","trust_boundary","timestamped_commitment","row_artifact_chain"}
    if not exact(e,keys,"evidence",problems): return
    if e["schema_version"]!=EVIDENCE_SCHEMA: problems.append("evidence.schema_version: unknown schema")
    if exact(e["policy_document"],{"reference","sha256"},"evidence.policy_document",problems):
        if not isinstance(e["policy_document"]["reference"],str) or not e["policy_document"]["reference"]: problems.append("evidence.policy_document.reference: required")
        if not issha(e["policy_document"]["sha256"]): problems.append("evidence.policy_document.sha256: malformed")
    if not isinstance(e["workspace_manifest"],list): problems.append("evidence.workspace_manifest: array required")
    else:
        seen=set()
        for i,x in enumerate(e["workspace_manifest"]):
            path=f"evidence.workspace_manifest[{i}]"
            if exact(x,{"path","sha256","byte_count"},path,problems):
                p=x["path"]
                if not isinstance(p,str) or not p or p.startswith("/") or "\\" in p or ".." in p.split("/") or p in seen: problems.append(f"{path}.path: invalid or duplicate")
                seen.add(p)
                if not issha(x["sha256"]): problems.append(f"{path}.sha256: malformed")
                if not isinstance(x["byte_count"],int) or isinstance(x["byte_count"],bool) or x["byte_count"]<0: problems.append(f"{path}.byte_count: invalid")
    if not isinstance(e["access_log"],list): problems.append("evidence.access_log: array required")
    else:
        for i,x in enumerate(e["access_log"]):
            path=f"evidence.access_log[{i}]"
            if exact(x,{"artifact_reference","artifact_sha256","declared_purpose"},path,problems):
                if not isinstance(x["artifact_reference"],str) or not x["artifact_reference"]: problems.append(f"{path}.artifact_reference: required")
                if not issha(x["artifact_sha256"]): problems.append(f"{path}.artifact_sha256: malformed")
                if not isinstance(x["declared_purpose"],str) or not x["declared_purpose"]: problems.append(f"{path}.declared_purpose: required")
    comp=e["completion_declaration"]
    if exact(comp,{"declared_timestamp","candidate_manifest_digest","actor_identity"},"evidence.completion_declaration",problems):
        if not isinstance(comp["declared_timestamp"],str) or not comp["declared_timestamp"]: problems.append("evidence.completion_declaration.declared_timestamp: required")
        if not issha(comp["candidate_manifest_digest"]): problems.append("evidence.completion_declaration.candidate_manifest_digest: malformed")
        if not isinstance(comp["actor_identity"],str) or not comp["actor_identity"]: problems.append("evidence.completion_declaration.actor_identity: required")
    if not isinstance(e["row_artifact_chain"],list): problems.append("evidence.row_artifact_chain: array required")
    else:
        want={"cohort_key","prompt_reference","prompt_sha256","draft_reference","draft_sha256","candidate_reference","candidate_sha256"}; seen=set()
        for i,x in enumerate(e["row_artifact_chain"]):
            path=f"evidence.row_artifact_chain[{i}]"
            if exact(x,want,path,problems):
                if not valid_key(x["cohort_key"]): problems.append(f"{path}.cohort_key: malformed")
                elif keyname(x["cohort_key"]) in seen: problems.append(f"{path}.cohort_key: duplicate {keyname(x['cohort_key'])}")
                seen.add(keyname(x["cohort_key"]))
                for f in ("prompt_reference","draft_reference","candidate_reference"):
                    v=x[f]
                    if not isinstance(v,str) or not v or v.startswith("/") or ".." in v.split("/"): problems.append(f"{path}.{f}: invalid reference")
                for f in ("prompt_sha256","draft_sha256","candidate_sha256"):
                    if not issha(x[f]): problems.append(f"{path}.{f}: malformed")
    if e["trust_boundary"]!=EVIDENCE_TRUST_BOUNDARY: problems.append("evidence.trust_boundary: verbatim mismatch")
    if e["timestamped_commitment"] is not None:
        c=e["timestamped_commitment"]
        if exact(c,{"kind","reference","note"},"evidence.timestamped_commitment",problems):
            if c["kind"] not in ("sigsum","tsa","other"): problems.append("evidence.timestamped_commitment.kind: invalid")
            if not isinstance(c["reference"],str) or not c["reference"]: problems.append("evidence.timestamped_commitment.reference: required")
            if not isinstance(c["note"],str): problems.append("evidence.timestamped_commitment.note: string required")
            elif "verified" in c["note"].lower() and ("authentic" in c["note"].lower() or "proves" in c["note"].lower() or "verified timestamp" in c["note"].lower()): problems.append("evidence.timestamped_commitment.note: verified-authenticity claim prohibited")
    scan(e,"evidence",problems)

def validate_candidate(obj,path,problems):
    keys={"schema_version","atom","params","types","struct_defs","requires","ensures","provenance","policy_id"}
    if not exact(obj,keys,path,problems): return
    if obj["schema_version"]!="mumei-demo.iteration2-candidate/v1": problems.append(f"{path}.schema_version: mismatch")
    if not isinstance(obj["atom"],str) or not obj["atom"]: problems.append(f"{path}.atom: required")
    if not isinstance(obj["params"],list) or not all(isinstance(x,dict) and set(x)=={"name","type"} and isinstance(x["name"],str) and x["name"] and isinstance(x["type"],str) and x["type"] for x in obj["params"]): problems.append(f"{path}.params: malformed")
    if not isinstance(obj["types"],dict): problems.append(f"{path}.types: object required")
    elif isinstance(obj["params"],list) and set(obj["types"])!={x.get("name") for x in obj["params"] if isinstance(x,dict)}: problems.append(f"{path}.types: keys must exactly equal params names")
    if not isinstance(obj["struct_defs"],list) or not all(isinstance(x,str) and x for x in obj["struct_defs"]): problems.append(f"{path}.struct_defs: malformed")
    for f in ("requires","ensures"):
        if not isinstance(obj[f],str) or not obj[f]: problems.append(f"{path}.{f}: required")
    if not isinstance(obj["provenance"],dict) or not obj["provenance"]: problems.append(f"{path}.provenance: object required")
    if not isinstance(obj["policy_id"],str) or not obj["policy_id"]: problems.append(f"{path}.policy_id: required")

def forbidden_access(entry):
    s=(entry.get("artifact_reference","")+" "+entry.get("declared_purpose","")).lower()
    return ("iteration-1" in s and "outcome" in s) or ("iteration-2" in s and ("outcome" in s or "report" in s or "evaluation plan" in s)) or ("cohort" in s and "assignment" in s) or "decision table" in s or "measurement" in s

def load_bundle(root):
    problems=[]
    pin_path=root/"PINNED_SOURCE.json"
    if not pin_path.exists():
        problems.append("PINNED_SOURCE.json: bytes absent")
        return {}, {}, {}, problems
    pin=parse(pin_path.read_bytes(),"PINNED_SOURCE.json",problems) or {}
    if pin.get("schema")!=PIN_SCHEMA: problems.append("pin.schema: mismatch")
    if not isinstance(pin.get("synthetic_fixture"),bool): problems.append("pin.synthetic_fixture: boolean required")
    if pin.get("boundary")!=BOUNDARY: problems.append("pin.boundary: mismatch")
    files={}; refs={}
    for i,e in enumerate(pin.get("files") or []):
        if not exact(e,{"path","sha256","role","reference"},f"pin.files[{i}]",problems): continue
        if not isinstance(e["path"],str) or not e["path"] or e["path"].startswith("/") or "\\" in e["path"] or ".." in e["path"].split("/"):
            problems.append("pin.files: invalid bundle-relative path")
            continue
        p=root/e["path"]
        if e["role"] not in {"generation_policy","generation_evidence","candidate_manifest","measurement_report","workspace","artifact"}: problems.append(f"{e['path']}: unsupported role")
        if e["path"] in files: problems.append(f"{e['path']}: duplicate bundle path")
        if not p.exists(): problems.append(f"{e['path']}: bytes absent"); continue
        data=p.read_bytes()
        if sha(data)!=e["sha256"]: problems.append(f"{e['path']}: pinned sha256 mismatch")
        files[e["path"]]={"bytes":data,"role":e["role"],"path":e["path"]}
        if e["role"]=="artifact":
            if not isinstance(e["reference"],str) or not e["reference"].startswith("artifact://"): problems.append(f"{e['path']}: artifact reference must be artifact://")
            elif e["reference"] in refs: problems.append(f"{e['path']}: duplicate artifact reference")
            else: refs[e["reference"]]={"bytes":data,"path":e["path"]}
        elif e["reference"] is not None: problems.append(f"{e['path']}: non-artifact reference prohibited")
    return pin,files,refs,problems

def recheck(bundle:Path|None=None):
    root=bundle or Path(__file__).resolve().parents[1]/"evidence"/"iteration2-generation-synthetic"
    pin,files,refs,problems=load_bundle(root); checks=[]
    def check(name,before): checks.append({"check":name,"ok":len(problems)==before,"detail":name.replace('_',' ')})
    before=len(problems)
    byrole={}
    for path,x in files.items(): byrole.setdefault(x["role"],[]).append(x)
    for role in ("generation_policy","generation_evidence","candidate_manifest","measurement_report"):
        if len(byrole.get(role,[]))!=1: problems.append(f"bundle: exactly one {role} required")
    policy=parse(byrole["generation_policy"][0]["bytes"],"generation policy",problems) if len(byrole.get("generation_policy",[]))==1 else None
    evidence=parse(byrole["generation_evidence"][0]["bytes"],"generation evidence",problems) if len(byrole.get("generation_evidence",[]))==1 else None
    manifest=parse(byrole["candidate_manifest"][0]["bytes"],"candidate manifest",problems) if len(byrole.get("candidate_manifest",[]))==1 else None
    report=parse(byrole["measurement_report"][0]["bytes"],"measurement report",problems) if len(byrole.get("measurement_report",[]))==1 else None
    if isinstance(policy,dict): validate_policy(policy,problems)
    if isinstance(evidence,dict): validate_evidence(evidence,problems)
    check("policy_and_evidence_shape",before)

    before=len(problems)
    if isinstance(evidence,dict) and isinstance(policy,dict):
        pref=evidence.get("policy_document",{}); item=files.get(pref.get("reference"))
        if item is None: problems.append("evidence.policy_document: unresolved workspace bytes")
        elif sha(item["bytes"])!=pref.get("sha256"): problems.append("evidence.policy_document: sha256 does not recompute")
    if isinstance(manifest,dict):
        if set(manifest)!={"schema_version","entries"} or manifest.get("schema_version")!=CANDIDATE_MANIFEST_SCHEMA or not isinstance(manifest.get("entries"),list): problems.append("candidate manifest: schema shape mismatch")
        else:
            seen=set()
            for i,e in enumerate(manifest["entries"]):
                path=f"candidate_manifest.entries[{i}]"
                if exact(e,{"cohort_key","artifact_reference","sha256","byte_count"},path,problems):
                    if not valid_key(e["cohort_key"]): problems.append(f"{path}.cohort_key: malformed")
                    elif keyname(e["cohort_key"]) in seen: problems.append(f"{path}.cohort_key: duplicate")
                    seen.add(keyname(e["cohort_key"]))
                    if not isinstance(e["artifact_reference"],str) or not e["artifact_reference"].startswith("artifact://"): problems.append(f"{path}.artifact_reference: artifact:// required")
                    if not issha(e["sha256"]): problems.append(f"{path}.sha256: malformed")
                    if not isinstance(e["byte_count"],int) or isinstance(e["byte_count"],bool): problems.append(f"{path}.byte_count: integer required")
    if isinstance(evidence,dict) and isinstance(manifest,dict) and isinstance(evidence.get("completion_declaration"),dict):
        cm=byrole.get("candidate_manifest",[None])[0]
        if cm and sha(cm["bytes"])!=evidence["completion_declaration"].get("candidate_manifest_digest"): problems.append("evidence.completion_declaration: candidate manifest digest mismatch")
        for i,w in enumerate(evidence.get("workspace_manifest") or []):
            if not isinstance(w,dict): continue
            item=files.get(w.get("path"))
            if item is None: problems.append(f"evidence.workspace_manifest[{i}]: unresolved workspace bytes {w.get('path')}")
            else:
                if sha(item["bytes"])!=w.get("sha256"): problems.append(f"evidence.workspace_manifest[{i}]: sha256 mismatch")
                if len(item["bytes"])!=w.get("byte_count"): problems.append(f"evidence.workspace_manifest[{i}]: byte_count mismatch")
        for i,e in enumerate(evidence.get("access_log") or []):
            if not isinstance(e,dict): continue
            if forbidden_access(e): problems.append(f"evidence.access_log[{i}]: forbidden input access")
            reference=e.get("artifact_reference")
            purpose=e.get("declared_purpose") if isinstance(e.get("declared_purpose"),str) else ""
            item=refs.get(reference) if isinstance(reference,str) else None
            if isinstance(reference,str) and not reference.startswith("artifact://"):
                item=files.get(reference)
                if item is not None:
                    if sha(item["bytes"])!=e.get("artifact_sha256"): problems.append(f"evidence.access_log[{i}]: bundled external input sha256 mismatch")
                elif "original benchmark defect metadata" not in purpose: problems.append(f"evidence.access_log[{i}]: non-artifact input reference is only accepted for declared original benchmark metadata external pins")
                continue
            if item is None: problems.append(f"evidence.access_log[{i}]: artifact input reference unresolved")
            elif sha(item["bytes"])!=e.get("artifact_sha256"): problems.append(f"evidence.access_log[{i}]: sha256 mismatch")
    check("workspace_and_access_digest_chain",before)

    before=len(problems)
    if isinstance(evidence,dict) and isinstance(manifest,dict) and isinstance(report,dict):
        entries=manifest.get("entries") if isinstance(manifest.get("entries"),list) else []
        mentries={keyname(e.get("cohort_key")):e for e in entries if isinstance(e,dict) and valid_key(e.get("cohort_key"))}
        rows=report.get("rows") if isinstance(report.get("rows"),list) else []
        seen_report_keys=set()
        for i,r in enumerate(rows):
            if not isinstance(r,dict) or not valid_key(r.get("cohort_key")):
                problems.append(f"measurement_report.rows[{i}]: valid cohort_key required")
                continue
            rendered=keyname(r["cohort_key"])
            if rendered in seen_report_keys: problems.append(f"measurement_report.rows[{i}]: duplicate cohort_key")
            seen_report_keys.add(rendered)
            ca=r.get("candidate_artifact")
            if exact(ca,{"reference","sha256"},f"measurement_report.rows[{i}].candidate_artifact",problems):
                if not isinstance(ca["reference"],str) or not ca["reference"].startswith("artifact://"): problems.append(f"measurement_report.rows[{i}].candidate_artifact.reference: artifact:// required")
                if not issha(ca["sha256"]): problems.append(f"measurement_report.rows[{i}].candidate_artifact.sha256: malformed")
        rrows={keyname(r.get("cohort_key")):r for r in rows if isinstance(r,dict) and valid_key(r.get("cohort_key"))}
        chain=evidence.get("row_artifact_chain") if isinstance(evidence.get("row_artifact_chain"),list) else []
        crows={keyname(c.get("cohort_key")):c for c in chain if isinstance(c,dict) and valid_key(c.get("cohort_key"))}
        if set(crows)!=set(mentries) or set(crows)!=set(rrows): problems.append("row_artifact_chain: cohort key coverage does not exactly match candidate manifest and report rows")
        for key,c in sorted(crows.items()):
            me=mentries.get(key); row=rrows.get(key); cref=c.get("candidate_reference"); item=refs.get(cref)
            if not isinstance(cref,str) or not cref.startswith("artifact://"): problems.append(f"row_artifact_chain.{key}: candidate_reference must be artifact://")
            elif item is None: problems.append(f"row_artifact_chain.{key}: candidate reference unresolved")
            elif sha(item["bytes"])!=c.get("candidate_sha256"): problems.append(f"row_artifact_chain.{key}: candidate sha256 does not recompute")
            if me and (me.get("artifact_reference")!=cref or me.get("sha256")!=c.get("candidate_sha256") or item and len(item["bytes"])!=me.get("byte_count")): problems.append(f"row_artifact_chain.{key}: candidate manifest pin mismatch")
            ca=(row or {}).get("candidate_artifact") if isinstance((row or {}).get("candidate_artifact"),dict) else {}
            if ca.get("reference")!=cref or ca.get("sha256")!=c.get("candidate_sha256"): problems.append(f"row_artifact_chain.{key}: report candidate pin mismatch")
            for field in ("prompt","draft"):
                ref=c.get(field+"_reference"); item2=files.get(ref)
                if item2 is None: problems.append(f"row_artifact_chain.{key}: {field} workspace bytes unresolved")
                elif sha(item2["bytes"])!=c.get(field+"_sha256"): problems.append(f"row_artifact_chain.{key}: {field} sha256 mismatch")
                elif item2["bytes"].lstrip().startswith((b"{",b"[")):
                    obj=parse(item2["bytes"],f"{field} {key}",problems)
                    if obj is not None:
                        if field=="draft": validate_candidate(obj,f"{field}.{key}",problems)
                        scan(obj,f"{field}.{key}",problems)
                elif SECRET.search(item2["bytes"].decode("utf-8","ignore")): problems.append(f"row_artifact_chain.{key}: {field} contains secret-looking text")
            if item and item["bytes"].lstrip().startswith(b"{"):
                obj=parse(item["bytes"],f"candidate {key}",problems)
                if obj is not None:
                    validate_candidate(obj,f"candidate.{key}",problems)
                    if isinstance(policy,dict) and obj.get("policy_id")!=policy.get("policy_id"): problems.append(f"candidate.{key}: policy_id does not match generation policy")
                    scan(obj,f"candidate.{key}",problems)
    check("row_chain_candidate_manifest_report_alignment",before)

    before=len(problems)
    synthetic=pin.get("synthetic_fixture")
    if isinstance(report,dict):
        if synthetic is True and report.get("synthetic") is not True: problems.append("measurement_report: synthetic bundle requires synthetic=true report marker")
        if synthetic is False and report.get("synthetic") is not False: problems.append("measurement_report: real-shaped bundle requires synthetic=false report marker")
    for path,x in files.items():
        if x["bytes"].lstrip().startswith(b"{"):
            obj=parse(x["bytes"],path,problems)
            if isinstance(obj,dict) and synthetic is True and "synthetic" in obj and obj.get("synthetic") is not True: problems.append(f"{path}: optional synthetic marker must be true")
            if isinstance(obj,dict) and synthetic is False and "synthetic" in obj: problems.append(f"{path}: real-shaped bundle contains synthetic marker")
    check("declared_evidence_class_consistency",before)

    scope=["generation policy schema/verbatim declaration exactness","generation evidence schema and trust-boundary exactness","workspace digest and byte-count recomputation for bundled bytes","row prompt/draft/candidate digest chain and candidate manifest/report pin agreement","forbidden-input access declaration scan"]
    outcome="verified" if not problems else "not_established"
    result={"schema":RESULT_SCHEMA,"outcome":outcome,"boundary":BOUNDARY,"consumer_verified":scope if outcome=="verified" else [],"consumer_verification_scope":scope,"producer_declared_not_consumer_verified":["LLM output quality, honesty, and correctness","actual uniform-blind behavior during generation","workspace manifest completeness","access log completeness and declared purposes","actor identity and declared timestamps","timestamped commitment authenticity","benchmark input bytes not supplied as bundle artifacts","semantic adequacy, correctness, approval, resolution, separation, detection, and semantic equivalence"],"checks":checks,"problems":problems}
    return result,0 if outcome=="verified" else 1

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("bundle",nargs="?",type=Path); a=ap.parse_args(); r,c=recheck(a.bundle); print(json.dumps(r,ensure_ascii=False,indent=2)); return c
if __name__=="__main__": sys.exit(main())
