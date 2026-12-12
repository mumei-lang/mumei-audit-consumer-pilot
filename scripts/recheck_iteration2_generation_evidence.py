#!/usr/bin/env python3
"""Independent consumer re-check of iteration-2 generation evidence in a v1 bundle."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import evidence_containment
import iteration2_producer_compatibility as producer_compat
import recheck_iteration2_v2_evidence as base

BUNDLE_SCHEMA="mumei-audit-consumer-pilot.iteration2-v2-evidence-bundle/v1"
RESULT_SCHEMA="mumei-audit-consumer-pilot.iteration2-generation-evidence-recheck/v0"
POLICY_SCHEMA="mumei-demo.iteration2-generation-policy/v0"
EVIDENCE_SCHEMA="mumei-demo.iteration2-generation-evidence/v0"
CANDIDATE_MANIFEST_SCHEMA="mumei-demo.iteration2-candidate-manifest/v0"
RUNNER_IDENTITY="generate_iteration2_candidates.py@v0"
BOUNDARY="independent consumer re-check of generation evidence byte integrity, schema exactness, digest chains, frozen-plan binding, and forbidden-input declarations only — never LLM honesty, output quality, uniform-blind behavior, correctness, adequacy, approval, resolution, separation, detection, or semantic equivalence"
PRODUCER_REFERENCE_COMMIT=producer_compat.CURRENT_PRODUCER_REFERENCE_COMMIT
PRODUCER_REVISION_COMPATIBILITY=producer_compat.PRODUCER_REVISION_COMPATIBILITY
POLICY_UNIFORM_BLIND_DECLARATION="uniform-blind generation: no iteration-1 outcome knowledge is used for any row, including visible/training rows; visibility partitioning is trivially satisfied"
POLICY_COHORT_INDEPENDENCE_DECLARATION="candidates are generated per defect-row without consulting cohort assignment; assignment is a pure function of defect ids applied after generation completes"
EVIDENCE_TRUST_BOUNDARY="workspace manifest completeness, access log completeness, and declared timestamps are producer declarations, not machine-verified; digest chains verify byte integrity only; optional timestamped-commitment references are opaque here — their authenticity is never verified in this lane and presence is never a verified claim"
REQUIRED_FORBIDDEN=["iteration-1 outcome fields for any row","iteration-2 evaluation plan or cohort assignments","decision table contents or classification feedback","any prior measurement artifacts"]
REQUIRED_ALLOW=["original benchmark defect metadata","baseline contract text","reference port signatures","defect-agnostic strengthening principles"]
SECRET_KEY=re.compile(r"(?i)(token|secret|password|api[-_]?key|credential|bearer|authorization)")
TOKEN_STRUCTURE=re.compile(r'(?i)["\']?token["\']?\s*[:=]\s*["\']?[^\s"\'}]+')
API_KEY_SHAPE=re.compile(r"(sk-(?:(?:live|test|proj)-[A-Za-z0-9_-]{12,}|[A-Za-z0-9]{20,})|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{20,}|AKIA[0-9A-Z]{16})")
SECRET_VALUE=re.compile(r"(?i)(secret|password|api[-_]?key|credential|bearer|authorization)")
def secret_text(value): return bool(SECRET_VALUE.search(value) or TOKEN_STRUCTURE.search(value) or API_KEY_SHAPE.search(value))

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

def reject_constant(value):
    raise ValueError(f"non-finite JSON constant {value}")

def parse(data,label,problems):
    try: return json.loads(data,object_pairs_hook=unique_object,parse_constant=reject_constant)
    except ValueError as e: problems.append(f"{label}: malformed strict JSON — {type(e).__name__}"); return None

def scan(obj,path,problems,floats=True):
    if isinstance(obj,dict):
        for k,v in obj.items():
            if isinstance(k,str) and SECRET_KEY.search(k): problems.append(f"{path}: secret-looking key prohibited")
            scan(v,f"{path}.{k}",problems,floats)
    elif isinstance(obj,list):
        for i,v in enumerate(obj): scan(v,f"{path}[{i}]",problems,floats)
    elif isinstance(obj,float) and floats: problems.append(f"{path}: floats prohibited")
    elif isinstance(obj,str) and len(obj)>20 and secret_text(obj): problems.append(f"{path}: secret-looking string value prohibited")

def keyname(k): return f"{k.get('id')}/run{k.get('run')}" if isinstance(k,dict) else ""
def valid_key(k): return isinstance(k,dict) and set(k)=={"id","run"} and isinstance(k.get("id"),str) and isinstance(k.get("run"),int) and not isinstance(k.get("run"),bool)

def validate_policy(p,problems,lane_aware_round7=False,expected_guidance_variant=None):
    keys={"schema_version","policy_id","inputs_allowlist","forbidden_inputs","uniform_blind_declaration","cohort_independence_declaration","llm_identity","output_artifact_rule","candidate_artifact_format","llm_output_boundary"}
    if lane_aware_round7: keys.add("guidance_variant")
    elif "guidance_variant" in p: problems.append("policy.guidance_variant: unexpected outside round-7 lane compatibility")
    if not exact(p,keys,"policy",problems): return
    if lane_aware_round7 and p.get("guidance_variant") not in {"protection","naturalistic"}: problems.append("policy.guidance_variant: must be exactly protection or naturalistic")
    elif lane_aware_round7 and expected_guidance_variant is not None and p.get("guidance_variant") != expected_guidance_variant: problems.append("policy.guidance_variant: does not match frozen plan lane")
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
        if rule["artifact_format"]!="mumei-demo.iteration2-candidate/v1": problems.append("policy.output_artifact_rule.artifact_format: must pin iteration2-candidate/v1")
        if rule["digest_algorithm"]!="sha256": problems.append("policy.output_artifact_rule.digest_algorithm: must be sha256")
        if rule["per_row_artifacts"] is not True: problems.append("policy.output_artifact_rule.per_row_artifacts: must be true")
    if p["candidate_artifact_format"]!="mumei-demo.iteration2-candidate/v1": problems.append("policy.candidate_artifact_format: must exactly pin iteration2-candidate/v1")
    if p["llm_output_boundary"]!="live LLM output is untrusted draft bytes: model identity, prompt digests, and decode parameters pin what was declared, never the quality, honesty, or correctness of the output": problems.append("policy.llm_output_boundary: verbatim mismatch")
    scan(p,"policy",problems)

def validate_evidence(e,problems):
    keys={"schema_version","policy_document","workspace_manifest","access_log","row_artifact_chain","completion_declaration","trust_boundary","timestamped_commitment"}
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
                if evidence_containment.strict_relpath(p) is None or p in seen: problems.append(f"{path}.path: invalid or duplicate")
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

def validate_contract_fields(obj,path,problems):
    if not isinstance(obj,dict): problems.append(f"{path}: object required"); return
    if not isinstance(obj.get("atom"),str) or not obj.get("atom"): problems.append(f"{path}.atom: required")
    params=obj.get("params")
    if not isinstance(params,list) or not params or not all(isinstance(x,dict) and set(x)=={"name","type"} and isinstance(x["name"],str) and x["name"] and isinstance(x["type"],str) and x["type"] for x in params): problems.append(f"{path}.params: malformed")
    types=obj.get("types")
    if not isinstance(types,dict) or not all(isinstance(k,str) and isinstance(v,str) and v for k,v in types.items()): problems.append(f"{path}.types: malformed")
    elif isinstance(params,list):
        declared={x.get("name"):x.get("type") for x in params if isinstance(x,dict) and isinstance(x.get("name"),str)}
        if set(types)!=set(declared): problems.append(f"{path}.types: keys must exactly equal params names")
        else:
            for name,ptype in declared.items():
                if types.get(name)!=ptype: problems.append(f"{path}.types.{name}: must match params type verbatim")
    if not isinstance(obj.get("struct_defs"),list) or not all(isinstance(x,str) and x for x in obj.get("struct_defs",[])): problems.append(f"{path}.struct_defs: malformed")
    for f in ("requires","ensures"):
        if not isinstance(obj.get(f),str) or not obj.get(f): problems.append(f"{path}.{f}: required")

def validate_candidate(obj,path,problems,plan_class=None):
    keys={"schema_version","atom","params","types","struct_defs","requires","ensures","provenance","policy_id"}
    if not exact(obj,keys,path,problems): return
    if obj["schema_version"]!="mumei-demo.iteration2-candidate/v1": problems.append(f"{path}.schema_version: mismatch")
    validate_contract_fields(obj,path,problems)
    prov=obj["provenance"]
    if exact(prov,{"class","rendered_by"},f"{path}.provenance",problems):
        if prov["class"] not in {"synthetic","producer_declared"}: problems.append(f"{path}.provenance.class: outside enum")
        if prov["rendered_by"]!=RUNNER_IDENTITY: problems.append(f"{path}.provenance.rendered_by: mechanical runner identity mismatch")
        if plan_class is not None and prov["class"]!=plan_class: problems.append(f"{path}.provenance.class: does not match frozen plan provenance class")
    if not isinstance(obj["policy_id"],str) or not obj["policy_id"]: problems.append(f"{path}.policy_id: required")

def forbidden_access(entry):
    s=(entry.get("artifact_reference","")+" "+entry.get("declared_purpose","")).lower()
    return ("iteration-1" in s and "outcome" in s) or ("iteration-2" in s and ("outcome" in s or "report" in s or "evaluation plan" in s)) or ("cohort" in s and "assignment" in s) or "decision table" in s or "measurement" in s

def load_bundle(root):
    problems=[]; pin_path=root/"PINNED_SOURCE.json"
    contamination=[]
    if evidence_containment.reject_symlink_contamination(root,"bundle",contamination): return {},{},{},{},problems+contamination
    pin_read=evidence_containment.pin_read_problems(root,"PINNED_SOURCE.json")
    if pin_read: return {},{},{},{},problems+[f"PINNED_SOURCE.json: {rp}" for rp in pin_read]
    if not pin_path.exists(): return {}, {}, {}, {}, problems+["PINNED_SOURCE.json: bytes absent"]
    pin=parse(pin_path.read_bytes(),"PINNED_SOURCE.json",problems) or {}
    if pin.get("schema")!=BUNDLE_SCHEMA: problems.append("pin.schema: generation lane consumes iteration2 v1 bundles only")
    exact(pin,{"schema","synthetic_fixture","boundary","producer_reference","files"},"pin",problems)
    if not isinstance(pin.get("synthetic_fixture"),bool): problems.append("pin.synthetic_fixture: boolean required")
    if pin.get("synthetic_fixture") is True and pin.get("boundary")!=base.BUNDLE_BOUNDARY: problems.append("pin.boundary: exact synthetic boundary mismatch")
    if pin.get("synthetic_fixture") is False and pin.get("boundary")!=base.REAL_SHAPED_BUNDLE_BOUNDARY: problems.append("pin.boundary: exact real-shaped boundary mismatch")
    producer=pin.get("producer_reference")
    if exact(producer,{"repository","merge_commit","note"},"pin.producer_reference",problems):
        producer_compat.validate_producer_reference(pin,producer,"generation",problems,"pin.producer_reference")
        if not isinstance(producer.get("note"),str) or not producer["note"]: problems.append("pin.producer_reference.note: required")
    files={}; refs={}; roles={"plan":[],"report":[]}
    for i,e in enumerate(pin.get("files") if isinstance(pin.get("files"),list) else []):
        path=f"pin.files[{i}]"
        if not isinstance(e,dict): problems.append(f"{path}: object required"); continue
        role=e.get("role"); want={"path","sha256","role"}|({"reference"} if role=="artifact" else set())
        if set(e)!=want: problems.append(f"{path}: exact keys violation"); continue
        if role not in {"plan","report","measurement_manifest","invalidation_record","artifact"}: problems.append(f"{path}.role: unsupported"); continue
        rel=e.get("path")
        if evidence_containment.strict_relpath(rel) is None: problems.append(f"{path}.path: unsafe"); continue
        read_problems=evidence_containment.pin_read_problems(root,rel)
        if read_problems: problems.extend(f"{path}.path: {rp}" for rp in read_problems); continue
        full=root/rel
        if not full.exists(): problems.append(f"{path}: bytes absent"); continue
        data=full.read_bytes()
        if sha(data)!=e.get("sha256"): problems.append(f"{path}: pinned sha256 mismatch")
        item={"bytes":data,"path":rel,"role":role}
        if rel in files: problems.append(f"{path}.path: duplicate bundle path")
        else: files[rel]=item
        if role=="artifact":
            ref=e.get("reference")
            if not isinstance(ref,str) or not ref: problems.append(f"{path}.reference: required")
            elif ref in refs: problems.append(f"{path}.reference: duplicate artifact reference")
            else: refs[ref]=item
        elif role in roles: roles[role].append(item)
    if len(roles["plan"])!=1: problems.append("bundle: exactly one frozen plan required")
    if len(roles["report"])>4: problems.append("bundle: at most four v2 measurement reports allowed")
    return pin,files,refs,roles,problems

def artifact_json(item,label,problems):
    return parse(item["bytes"],label,problems) if item else None

def recheck(bundle:Path|None=None):
    root=bundle or Path(__file__).resolve().parents[1]/"evidence"/"iteration2-generation-synthetic"
    pin,files,refs,roles,problems=load_bundle(root); checks=[]; external_benchmark_unbundled=False
    producer_reference=(pin or {}).get("producer_reference") if isinstance(pin,dict) else {}
    compatibility_entry=producer_compat.PRODUCER_REVISION_COMPATIBILITY.get((producer_reference or {}).get("merge_commit"),{})
    refusal_aware=bool(compatibility_entry.get("generation_refusal_accounting"))
    producer_lane_compat=bool(compatibility_entry.get("lane_aware_round7"))
    lane_aware_round7=False
    plan_lane=None
    def check(name,before): checks.append({"check":name,"ok":len(problems)==before,"detail":name.replace('_',' ')})
    before=len(problems)
    plan=artifact_json((roles.get("plan") or [None])[0],"frozen plan",problems)
    if isinstance(plan,dict):
        base.validate_plan(plan,problems,refusal_aware=refusal_aware)
        plan_lane=base.ROUND7_LANE_PLAN_DIGESTS.get(base.plan_digest(plan))
        lane_aware_round7=producer_lane_compat and plan_lane is not None
    else: problems.append("frozen plan: invalid object")
    if isinstance(plan,dict):
        all_plan_keys=set()
        for cohort_doc in (plan.get("cohorts") or {}).values():
            for key in (cohort_doc or {}).get("keys") or []:
                if valid_key(key): all_plan_keys.add(keyname(key))
        refused=set(((plan.get("candidate_generation") or {}).get("refused_rows")) or []) if refusal_aware else set()
        measurable=bool(all_plan_keys-refused)
        if measurable and not roles.get("report"): problems.append("bundle: at least one v2 measurement report required for candidate-pin projection")
        if not measurable and roles.get("report"): problems.append("bundle: measurement reports present although every frozen plan row is generation-refused")
    reports={}
    for item in roles.get("report",[]):
        doc=artifact_json(item,item["path"],problems)
        if isinstance(doc,dict):
            before_report=len(problems); base.validate_report_shape(doc,problems,refusal_aware=refusal_aware)
            cohort=doc.get("cohort")
            if cohort in reports: problems.append(f"{item['path']}: duplicate report cohort")
            elif len(problems)==before_report: reports[cohort]=(item,doc)
    if isinstance(plan,dict):
        plan_digest=base.plan_digest(plan)
        for cohort,(_item,doc) in reports.items():
            if doc.get("evaluation_plan_digest")!=plan_digest: problems.append(f"measurement report {cohort}: does not bind frozen plan digest")
            base.validate_cross(doc,plan,problems,refusal_aware=refusal_aware)
    check("v1_bundle_plan_and_v2_report_shape",before)

    before=len(problems)
    generation=plan.get("candidate_generation") if isinstance(plan,dict) else {}
    cpin=(generation or {}).get("candidate_bytes") or {}
    manifest_item=refs.get(cpin.get("manifest_reference"))
    if manifest_item is None: problems.append("frozen plan candidate manifest reference unresolved")
    else:
        if sha(manifest_item["bytes"])!=cpin.get("manifest_digest"): problems.append("frozen plan candidate manifest digest mismatch")
        if len(manifest_item["bytes"])!=cpin.get("byte_count"): problems.append("frozen plan candidate manifest byte_count mismatch")
    manifest=artifact_json(manifest_item,"candidate manifest",problems) if manifest_item else None
    if isinstance(manifest,dict) and (set(manifest)!={"schema_version","entries"} or manifest.get("schema_version")!=CANDIDATE_MANIFEST_SCHEMA or not isinstance(manifest.get("entries"),list)): problems.append("candidate manifest: schema shape mismatch")
    policy_ref=((generation or {}).get("policy_document") or {}).get("reference")
    policy_item=refs.get(policy_ref)
    if policy_item is None: problems.append("frozen plan policy document reference unresolved")
    elif sha(policy_item["bytes"])!=((generation or {}).get("policy_document") or {}).get("sha256"): problems.append("frozen plan policy document digest mismatch")
    policy=artifact_json(policy_item,"generation policy",problems) if policy_item else None
    if isinstance(policy,dict): validate_policy(policy,problems,lane_aware_round7=lane_aware_round7,expected_guidance_variant=plan_lane)
    if isinstance(policy,dict) and isinstance(generation,dict) and policy.get("policy_id")!=generation.get("policy_id"): problems.append("frozen plan policy_id does not match policy document")
    check("frozen_plan_candidate_policy_binding",before)

    before=len(problems)
    evidence_item=refs.get("artifact://generation_evidence.json") or files.get("generation_evidence.json")
    if evidence_item is None: problems.append("generation evidence artifact unresolved")
    evidence=artifact_json(evidence_item,"generation evidence",problems) if evidence_item else None
    if isinstance(evidence,dict): validate_evidence(evidence,problems)
    if isinstance(evidence,dict) and policy_item is not None:
        pref=evidence.get("policy_document",{}); item=files.get(pref.get("reference"))
        if item is None: problems.append("evidence.policy_document: unresolved workspace bytes")
        elif sha(item["bytes"])!=pref.get("sha256"): problems.append("evidence.policy_document: sha256 does not recompute")
        elif sha(item["bytes"])!=sha(policy_item["bytes"]): problems.append("evidence.policy_document: bytes differ from frozen plan policy pin")
    check("generation_evidence_shape_and_policy_chain",before)

    before=len(problems)
    entries=manifest.get("entries") if isinstance(manifest,dict) and isinstance(manifest.get("entries"),list) else []
    mentries={}; plan_keys=set()
    if isinstance(plan,dict):
        for cohort in (plan.get("cohorts") or {}).values():
            for key in (cohort or {}).get("keys") or []:
                if valid_key(key): plan_keys.add(keyname(key))
    for i,e in enumerate(entries):
        path=f"candidate_manifest.entries[{i}]"
        if exact(e,{"cohort_key","artifact_reference","sha256","byte_count"},path,problems):
            if not valid_key(e["cohort_key"]): problems.append(f"{path}.cohort_key: malformed")
            elif keyname(e["cohort_key"]) in mentries: problems.append(f"{path}.cohort_key: duplicate")
            else: mentries[keyname(e["cohort_key"])]=e
            if not isinstance(e["artifact_reference"],str) or not e["artifact_reference"].startswith("artifact://"): problems.append(f"{path}.artifact_reference: artifact:// required")
            if not issha(e["sha256"]): problems.append(f"{path}.sha256: malformed")
            if not isinstance(e["byte_count"],int) or isinstance(e["byte_count"],bool) or e["byte_count"]<1: problems.append(f"{path}.byte_count: positive integer required")
    refused_keys=base.validate_refusals_chain(plan,refs,problems) if refusal_aware and isinstance(plan,dict) else set()
    overlap_refused=set(mentries)&refused_keys
    if overlap_refused: problems.append(f"candidate manifest: adopted entries overlap generation-refused keys {sorted(overlap_refused)}")
    unknown_refused=refused_keys-plan_keys
    if unknown_refused: problems.append(f"candidate_generation.refused_rows: keys absent from frozen plan cohorts {sorted(unknown_refused)}")
    expected_adopted=plan_keys-refused_keys
    if set(mentries)!=expected_adopted: problems.append(f"candidate manifest: adopted cohort coverage does not exactly match frozen plan under refusal-aware accounting; missing={sorted(expected_adopted-set(mentries))} extra={sorted(set(mentries)-expected_adopted)}")
    if refusal_aware and (set(mentries)|refused_keys)!=plan_keys: problems.append("generation exact coverage mismatch: adopted ∪ refused does not exactly equal frozen plan cohort keys")
    if isinstance(evidence,dict) and isinstance(evidence.get("completion_declaration"),dict) and manifest_item is not None and sha(manifest_item["bytes"])!=evidence["completion_declaration"].get("candidate_manifest_digest"): problems.append("evidence.completion_declaration: candidate manifest digest mismatch")
    check("candidate_manifest_shape_and_frozen_coverage",before)

    before=len(problems)
    if isinstance(evidence,dict):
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
            reference=e.get("artifact_reference"); purpose=e.get("declared_purpose") if isinstance(e.get("declared_purpose"),str) else ""
            item=refs.get(reference) if isinstance(reference,str) else None
            if isinstance(reference,str) and not reference.startswith("artifact://"):
                item=files.get(reference)
                if "original benchmark defect metadata" not in purpose: problems.append(f"evidence.access_log[{i}]: non-artifact input reference is only accepted for declared original benchmark metadata external pins")
                elif item is None: external_benchmark_unbundled=True
                elif sha(item["bytes"])!=e.get("artifact_sha256"): problems.append(f"evidence.access_log[{i}]: bundled external input sha256 mismatch")
                continue
            if item is None: problems.append(f"evidence.access_log[{i}]: artifact input reference unresolved")
            elif sha(item["bytes"])!=e.get("artifact_sha256"): problems.append(f"evidence.access_log[{i}]: sha256 mismatch")
    check("workspace_and_access_digest_chain",before)

    before=len(problems)
    report_rows={}
    for cohort,(_item,report) in reports.items():
        for i,row in enumerate(report.get("rows") or []):
            rendered=keyname(row.get("cohort_key")) if isinstance(row,dict) else ""
            if rendered:
                if rendered in report_rows: problems.append(f"measurement reports: duplicate cohort key {rendered}")
                report_rows[rendered]=row
    chain=evidence.get("row_artifact_chain") if isinstance(evidence,dict) and isinstance(evidence.get("row_artifact_chain"),list) else []
    crows={keyname(c.get("cohort_key")):c for c in chain if isinstance(c,dict) and valid_key(c.get("cohort_key"))}
    if set(crows)!=set(mentries) or set(crows)!=set(report_rows): problems.append(f"row_artifact_chain: cohort key coverage does not exactly match candidate manifest and v2 report rows; manifest_only={sorted(set(mentries)-set(crows))} chain_only={sorted(set(crows)-set(mentries))} report_projection_missing={sorted(set(crows)-set(report_rows))}")
    plan_class=((generation or {}).get("provenance") or {}).get("class")
    draft_objects={}; candidate_objects={}
    for key,c in sorted(crows.items()):
        me=mentries.get(key); row=report_rows.get(key); cref=c.get("candidate_reference"); item=refs.get(cref)
        if not isinstance(cref,str) or not cref.startswith("artifact://"): problems.append(f"row_artifact_chain.{key}: candidate_reference must be artifact://")
        elif item is None: problems.append(f"row_artifact_chain.{key}: candidate reference unresolved")
        elif sha(item["bytes"])!=c.get("candidate_sha256"): problems.append(f"row_artifact_chain.{key}: candidate sha256 does not recompute")
        if me and (me.get("artifact_reference")!=cref or me.get("sha256")!=c.get("candidate_sha256") or item and len(item["bytes"])!=me.get("byte_count")): problems.append(f"row_artifact_chain.{key}: candidate manifest pin mismatch")
        ca=(row or {}).get("candidate_artifact") if isinstance((row or {}).get("candidate_artifact"),dict) else {}
        if ca.get("reference")!=cref or ca.get("sha256")!=c.get("candidate_sha256"): problems.append(f"row_artifact_chain.{key}: v2 report candidate pin mismatch")
        for field in ("prompt","draft"):
            ref=c.get(field+"_reference"); item2=files.get(ref)
            if item2 is None: problems.append(f"row_artifact_chain.{key}: {field} workspace bytes unresolved")
            elif sha(item2["bytes"])!=c.get(field+"_sha256"): problems.append(f"row_artifact_chain.{key}: {field} sha256 mismatch")
            elif item2["bytes"].lstrip().startswith((b"{",b"[")):
                obj=parse(item2["bytes"],f"{field} {key}",problems)
                if obj is not None:
                    if field=="draft":
                        validate_contract_fields(obj,f"draft.{key}",problems)
                        draft_objects[key]=obj
                    scan(obj,f"{field}.{key}",problems)
            elif secret_text(item2["bytes"].decode("utf-8","ignore")): problems.append(f"row_artifact_chain.{key}: {field} contains secret-looking text")
        if item and item["bytes"].lstrip().startswith(b"{"):
            obj=parse(item["bytes"],f"candidate {key}",problems)
            if obj is not None:
                validate_candidate(obj,f"candidate.{key}",problems,plan_class)
                candidate_objects[key]=obj
                canonical=json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()
                if canonical!=item["bytes"]: problems.append(f"candidate.{key}: bytes are not canonical sorted compact JSON")
                if isinstance(policy,dict) and obj.get("policy_id")!=policy.get("policy_id"): problems.append(f"candidate.{key}: policy_id does not match generation policy")
                scan(obj,f"candidate.{key}",problems)
    for key,draft in draft_objects.items():
        candidate=candidate_objects.get(key)
        if isinstance(candidate,dict):
            for field in ("atom","params","types","struct_defs","requires","ensures"):
                if draft.get(field)!=candidate.get(field): problems.append(f"candidate.{key}: {field} does not exactly preserve the validated draft contract field")
    check("row_chain_manifest_report_and_candidate_integrity",before)

    before=len(problems)
    synthetic=pin.get("synthetic_fixture")
    for cohort,(_item,report) in reports.items():
        if synthetic is True and report.get("synthetic") is not True: problems.append(f"measurement report {cohort}: synthetic bundle requires synthetic=true report marker")
        if synthetic is False and report.get("synthetic") is not False: problems.append(f"measurement report {cohort}: real-shaped bundle requires synthetic=false report marker")
    if synthetic is False and plan_class!="producer_declared": problems.append("real-shaped bundle: candidate provenance must be producer_declared")
    for path,x in files.items():
        if x.get("role")!="artifact": continue
        if x["bytes"].lstrip().startswith(b"{"):
            obj=parse(x["bytes"],path,problems)
            if isinstance(obj,dict) and synthetic is True and "synthetic" in obj and obj.get("synthetic") is not True: problems.append(f"{path}: optional synthetic marker must be true")
            if isinstance(obj,dict) and synthetic is False and "synthetic" in obj: problems.append(f"{path}: real-shaped bundle contains synthetic marker")
    if synthetic is False:
        for ref in refs:
            if ref.startswith("synthetic://"): problems.append(f"artifact {ref}: real-shaped bundle rejects synthetic:// references")
    check("declared_evidence_class_consistency",before)

    scope=["generation policy schema/verbatim declaration exactness","generation evidence schema and trust-boundary exactness","frozen plan candidate/policy/refusals digest binding and adopted/refused exact coverage","workspace digest and byte-count recomputation for bundled bytes","row prompt/draft/candidate digest chain and candidate manifest/v2-report pin agreement","candidate type, provenance, canonicalization, and draft-contract preservation independent re-check","forbidden-input access declaration scan"]
    outcome="verified" if not problems else "not_established"
    producer_declared=["LLM output quality, honesty, and correctness","FAIL response byte content and refusal circumstances beyond pinned digest/byte-count/rejection-record shape","actual uniform-blind behavior during generation","workspace manifest completeness","access log completeness and declared purposes","actor identity and declared timestamps","timestamped commitment authenticity"]
    if external_benchmark_unbundled: producer_declared.append("benchmark input bytes referenced only by external pin and not bundled as artifact bytes")
    producer_declared.append("semantic adequacy, correctness, approval, resolution, separation, detection, and semantic equivalence")
    result={"schema":RESULT_SCHEMA,"outcome":outcome,"boundary":BOUNDARY,"consumer_verified":scope if outcome=="verified" else [],"consumer_verification_scope":scope,"integration":"consumes the same mumei-audit-consumer-pilot.iteration2-v2-evidence-bundle/v1 package emitted by the bundle packager; plan and report roles are read from that bundle, while generation workspace bytes resolve at bundle-root-relative paths and artifact:// references resolve as location addresses","producer_declared_not_consumer_verified":producer_declared,"checks":checks,"problems":problems}
    return result,0 if outcome=="verified" else 1

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("bundle",nargs="?",type=Path); a=ap.parse_args(); r,c=recheck(a.bundle); print(json.dumps(r,ensure_ascii=False,indent=2)); return c
if __name__=="__main__": sys.exit(main())
