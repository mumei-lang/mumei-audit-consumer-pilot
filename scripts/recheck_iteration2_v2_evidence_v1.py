#!/usr/bin/env python3
"""Multi-cohort iteration-2 evidence bundle v1 independent consumer re-check."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import evidence_containment
import iteration2_producer_compatibility as producer_compat
import recheck_iteration2_v2_evidence as base

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BUNDLE = ROOT / "evidence" / "iteration2-v2-full-protocol-synthetic"
BUNDLE_SCHEMA = "mumei-audit-consumer-pilot.iteration2-v2-evidence-bundle/v1"
RESULT_SCHEMA = "mumei-audit-consumer-pilot.iteration2-v2-evidence-recheck/v1"
MANIFEST_SCHEMA = "mumei-demo.iteration2-measurement-manifest/v0"
RECORD_SCHEMA = "mumei-demo.iteration2-invalidation-record/v0"
PRODUCER_REFERENCE_COMMIT = producer_compat.CURRENT_PRODUCER_REFERENCE_COMMIT
PRODUCER_REVISION_COMPATIBILITY = producer_compat.PRODUCER_REVISION_COMPATIBILITY
ACCESS_PHASES = {"pre_measurement", "measurement", "post_measurement"}
COHORT_SCOPES = set(base.COHORT_NAMES) | {"all"}
INVALIDATION_EFFECT = "entire_measurement"
HELD_OUT_RULE = "pre-evaluation access to held_out rows or artifacts invalidates the plan"
MANIFEST_TRUST_BOUNDARY = (
    "actor_identity, declared_timestamp, executor_identity declarations, and artifact_access_log completeness and access_phase declarations are producer declarations, not machine-verified; digest chains verify byte integrity only — never the truth of a declaration, the time, or the identity; access log omissions are undetectable; a measurement-phase declaration is honest only because pre-measurement access would be a self-defeating false declaration pinned in a permanent artifact"
)
RECORD_TRUST_BOUNDARY = (
    "actor_identity and declared_timestamp are producer declarations, not machine-verified; digest chains verify byte integrity only — never the truth of the declaration, the time, or the identity; trigger_scope records where the invalidation was detected, never its effect scope — the effect is always the entire measurement"
)
COMPLETION_DECLARATION = "measurement completion is declared for the cohorts_measured only; absence of this manifest means measurement is not complete and no outcomes are evidence"
PINNED_PIN_DECLARATION = "binary identity is pinned by sha256 digest — the executing binary bytes are byte-identical to the pinned digest; anything else is a declaration"
UNPINNED_PIN_DECLARATION = "binary identity is honestly declared unpinned: the executing binary was not digest-pinned, and measurement outcomes are executor-identity-unverifiable — binary_version and source_commit remain producer declarations only"


def sha(data: bytes) -> str:
    return base.sha256_bytes(data)


def validate_record(record, problems, path="record"):
    keys={"schema_version","evaluation_plan_digest","trigger_verbatim","trigger_source","trigger_scope","invalidation_effect","evidence_reference","actor_identity","declared_timestamp","trust_boundary","salvage_performed"}
    if not base.exact_keys(record,keys,path,problems): return
    if record["schema_version"]!=RECORD_SCHEMA: problems.append(f"{path}.schema_version: unknown schema")
    if not base.valid_sha256(record["evaluation_plan_digest"]): problems.append(f"{path}.evaluation_plan_digest: malformed")
    if not isinstance(record["trigger_verbatim"],str) or not record["trigger_verbatim"]: problems.append(f"{path}.trigger_verbatim: required")
    if not isinstance(record["trigger_source"],str) or not record["trigger_source"]: problems.append(f"{path}.trigger_source: required")
    scope=record["trigger_scope"]
    if base.exact_keys(scope,{"cohorts","entire_measurement"},f"{path}.trigger_scope",problems):
        cohorts=scope["cohorts"]
        if not isinstance(cohorts,list) or not cohorts or any(c not in base.COHORT_NAMES for c in cohorts) or len(set(cohorts))!=len(cohorts):
            problems.append(f"{path}.trigger_scope.cohorts: unique cohort members required")
        elif scope["entire_measurement"] is not True and scope["entire_measurement"] is not False:
            problems.append(f"{path}.trigger_scope.entire_measurement: boolean required")
        elif scope["entire_measurement"] != (set(cohorts)==set(base.COHORT_NAMES)):
            problems.append(f"{path}.trigger_scope: entire_measurement must reflect all-cohort detection position")
    if record["invalidation_effect"]!=INVALIDATION_EFFECT: problems.append(f"{path}.invalidation_effect: wholesale entire_measurement required")
    if record["salvage_performed"] is not False: problems.append(f"{path}.salvage_performed: partial salvage prohibited")
    ev=record["evidence_reference"]
    if base.exact_keys(ev,{"reference","sha256"},f"{path}.evidence_reference",problems):
        if not isinstance(ev["reference"],str) or not ev["reference"]: problems.append(f"{path}.evidence_reference.reference: required")
        if not base.valid_sha256(ev["sha256"]): problems.append(f"{path}.evidence_reference.sha256: malformed")
    if not isinstance(record["actor_identity"],str) or not record["actor_identity"]: problems.append(f"{path}.actor_identity: required")
    if not isinstance(record["declared_timestamp"],str) or not record["declared_timestamp"]: problems.append(f"{path}.declared_timestamp: required")
    if record["trust_boundary"]!=RECORD_TRUST_BOUNDARY: problems.append(f"{path}.trust_boundary: exact mismatch")


def validate_manifest(manifest, problems):
    keys={"schema_version","evaluation_plan_digest","executor_identity","cohorts_measured","artifact_access_log","invalidation_declaration","completion_declaration","actor_identity","declared_timestamp","trust_boundary"}
    if not base.exact_keys(manifest,keys,"manifest",problems): return
    if manifest["schema_version"]!=MANIFEST_SCHEMA: problems.append("manifest.schema_version: unknown schema")
    if not base.valid_sha256(manifest["evaluation_plan_digest"]): problems.append("manifest.evaluation_plan_digest: malformed")
    ex=manifest["executor_identity"]
    if base.exact_keys(ex,{"binary_version","source_commit","binary_sha256","pin_status","pin_declaration"},"manifest.executor_identity",problems):
        if not isinstance(ex["binary_version"],str) or not ex["binary_version"]: problems.append("manifest.executor_identity.binary_version: required")
        c=ex["source_commit"]
        if not isinstance(c,str) or len(c)!=40 or any(x not in "0123456789abcdef" for x in c): problems.append("manifest.executor_identity.source_commit: malformed")
        if ex["pin_status"]=="pinned":
            if not base.valid_sha256(ex["binary_sha256"]): problems.append("manifest.executor_identity.binary_sha256: malformed")
            if ex["pin_declaration"]!=PINNED_PIN_DECLARATION: problems.append("manifest.executor_identity.pin_declaration: pinned declaration mismatch")
        elif ex["pin_status"]=="unpinned":
            if ex["binary_sha256"] is not None: problems.append("manifest.executor_identity.binary_sha256: unpinned must be null")
            if ex["pin_declaration"]!=UNPINNED_PIN_DECLARATION: problems.append("manifest.executor_identity.pin_declaration: unpinned declaration mismatch")
        else: problems.append("manifest.executor_identity.pin_status: unknown")
    measured=manifest["cohorts_measured"]
    if not isinstance(measured,list) or any(c not in base.COHORT_NAMES for c in measured) or len(set(measured))!=len(measured):
        problems.append("manifest.cohorts_measured: unique cohort members required")
    log=manifest["artifact_access_log"]
    if not isinstance(log,list): problems.append("manifest.artifact_access_log: array required")
    elif not log and isinstance(measured,list) and measured:
        problems.append("manifest.artifact_access_log: empty log contradicts non-empty cohorts_measured")
    else:
        for i,e in enumerate(log):
            p=f"manifest.artifact_access_log[{i}]"
            if not base.exact_keys(e,{"script_identity","artifact_reference","artifact_sha256","cohort_scope","access_phase"},p,problems): continue
            for k in ("script_identity","artifact_reference"):
                if not isinstance(e[k],str) or not e[k]: problems.append(f"{p}.{k}: required")
            if not base.valid_sha256(e["artifact_sha256"]): problems.append(f"{p}.artifact_sha256: malformed")
            if not isinstance(e["cohort_scope"],str) or e["cohort_scope"] not in COHORT_SCOPES: problems.append(f"{p}.cohort_scope: unknown")
            if not isinstance(e["access_phase"],str) or e["access_phase"] not in ACCESS_PHASES: problems.append(f"{p}.access_phase: unknown")
    decl=manifest["invalidation_declaration"]
    if base.exact_keys(decl,{"invalidation_occurred","record_digests"},"manifest.invalidation_declaration",problems):
        if decl["invalidation_occurred"] is not True and decl["invalidation_occurred"] is not False: problems.append("manifest.invalidation_declaration.invalidation_occurred: boolean required")
        digs=decl["record_digests"]
        if not isinstance(digs,list) or not all(base.valid_sha256(d) for d in digs): problems.append("manifest.invalidation_declaration.record_digests: sha256 array required")
        elif decl["invalidation_occurred"] is False and digs: problems.append("manifest.invalidation_declaration: false requires empty record_digests")
        elif decl["invalidation_occurred"] is True and not digs: problems.append("manifest.invalidation_declaration: true requires record_digests")
    if manifest["completion_declaration"]!=COMPLETION_DECLARATION: problems.append("manifest.completion_declaration: exact mismatch")
    if not isinstance(manifest["actor_identity"],str) or not manifest["actor_identity"]: problems.append("manifest.actor_identity: required")
    if not isinstance(manifest["declared_timestamp"],str) or not manifest["declared_timestamp"]: problems.append("manifest.declared_timestamp: required")
    if manifest["trust_boundary"]!=MANIFEST_TRUST_BOUNDARY: problems.append("manifest.trust_boundary: exact mismatch")


def load_bundle(bundle):
    problems=[]; pin_path=bundle/"PINNED_SOURCE.json"
    contamination=[]
    if evidence_containment.reject_symlink_contamination(bundle,"bundle",contamination): return None,{},[],{},problems+contamination
    pin_read=evidence_containment.pin_read_problems(bundle,"PINNED_SOURCE.json")
    if pin_read: return None,{},[],{},problems+[f"PINNED_SOURCE.json: {rp}" for rp in pin_read]
    if not pin_path.exists(): return None,{},[],{},problems+["bundle: PINNED_SOURCE.json absent"]
    pin=base.parse_strict(pin_path.read_bytes(),"PINNED_SOURCE.json",problems)
    if not isinstance(pin,dict) or pin.get("schema")!=BUNDLE_SCHEMA:
        problems.append("bundle: schema missing or unsupported"); return pin,{},[],{},problems
    base.exact_keys(pin,{"schema","synthetic_fixture","boundary","producer_reference","files"},"bundle",problems)
    if pin.get("synthetic_fixture") is not True and pin.get("synthetic_fixture") is not False: problems.append("bundle.synthetic_fixture: boolean required")
    if pin.get("synthetic_fixture") is True or pin.get("synthetic_fixture") is False:
        expected_boundary=base.BUNDLE_BOUNDARY if pin.get("synthetic_fixture") is True else base.REAL_SHAPED_BUNDLE_BOUNDARY
        if pin.get("boundary")!=expected_boundary: problems.append("bundle.boundary: exact synthetic/real-shaped non-promotion boundary mismatch")
    elif not isinstance(pin.get("boundary"),str) or not pin.get("boundary"):
        problems.append("bundle.boundary: required non-empty string")
    producer=pin.get("producer_reference")
    if base.exact_keys(producer,{"repository","merge_commit","note"},"bundle.producer_reference",problems):
        producer_compat.validate_producer_reference(pin,producer,"measurement",problems,"bundle.producer_reference")
    roles={"plan":[],"report":[],"measurement_manifest":[],"invalidation_record":[]}; artifacts={}
    files=pin.get("files")
    if not isinstance(files,list) or not files: problems.append("bundle.files: non-empty array required"); files=[]
    for i,e in enumerate(files):
        p=f"bundle.files[{i}]"
        if not isinstance(e,dict): problems.append(f"{p}: object required"); continue
        role=e.get("role"); expected={"path","sha256","role"}|({"reference"} if role=="artifact" else set())
        if set(e)!=expected: problems.append(f"{p}: exact keys violation"); continue
        if not isinstance(role,str) or (role not in roles and role!="artifact"): problems.append(f"{p}.role: unsupported"); continue
        rel=e["path"]
        if evidence_containment.strict_relpath(rel) is None: problems.append(f"{p}.path: unsafe"); continue
        read_problems=evidence_containment.pin_read_problems(bundle,rel)
        if read_problems: problems.extend(f"{p}.path: {rp}" for rp in read_problems); continue
        full=bundle/rel
        if not full.exists(): problems.append(f"{p}: bytes missing"); continue
        data=full.read_bytes()
        if sha(data)!=e["sha256"]: problems.append(f"{p}: sha256 mismatch")
        item={"path":rel,"bytes":data,"sha256":sha(data),"entry":e}
        if role=="artifact":
            ref=e.get("reference")
            if not isinstance(ref,str) or not ref: problems.append(f"{p}.reference: required")
            elif ref in artifacts: problems.append(f"bundle: duplicate artifact reference {ref}")
            else: artifacts[ref]=item
        else: roles[role].append(item)
    if len(roles["plan"])!=1: problems.append("bundle: exactly one plan required")
    if len(roles["measurement_manifest"])>1: problems.append("bundle: at most one measurement_manifest allowed")
    if len(roles["report"])>4: problems.append("bundle: at most four cohort reports allowed")
    return pin,roles,roles["report"],artifacts,problems


def parse_item(item,label,problems):
    return base.parse_strict(item["bytes"],label,problems) if item else None


def result(problems,checks,demoted):
    scope=["multi-cohort bundle file/digest identity","plan/report exact schemas and frozen baseline/classification re-application","measurement manifest executor identity, full-cohort coverage agreement, and invalidation digest chain","strict access-reference resolution, per-cohort adopted/refused exact coverage, and artifact digest recomputation","bundle/report/plan evidence-class coherence and optional artifact marker consistency","candidate manifest/policy/artifact chain across all reports","iteration-1 baseline and witness artifact byte/verdict agreement"]
    outcome="verified" if not problems and not demoted else "not_established"
    return {"schema":RESULT_SCHEMA,"outcome":outcome,"boundary":"independent consumer re-check of internal consistency, digest integrity, schema exactness, strict reference resolution, evidence-class consistency, and wholesale invalidation demotion only — never correctness, adequacy, approval, resolution, separation, detection, or semantic-equivalence evidence","consumer_verified":scope if outcome=="verified" else [],"consumer_verification_scope":scope,"producer_declared_not_consumer_verified":["access log completeness and access-phase truth","actor identity and declared timestamps","executor binary existence/authenticity and policy-document authority","FAIL response byte content and refusal circumstances beyond pinned digest/byte-count/rejection-record shape","semantic appropriateness of candidate artifacts and measurement outcomes unless independently re-executed","held-out non-access and freeze-time process ordering beyond strict resolution of declared log entries","semantic adequacy, correctness, approval, resolution, separation, detection, and semantic equivalence"],"wholesale_invalidation_demotion":demoted,"checks":checks,"problems":problems}


def recheck(bundle: Path|None=None):
    bundle=bundle or DEFAULT_BUNDLE; problems=[]; checks=[]
    def check(name,before): checks.append({"check":name,"ok":len(problems)==before,"detail":name.replace('_',' ')})
    pin,roles,report_items,artifacts,lp=load_bundle(bundle); before=len(problems); problems.extend(lp); check("bundle_v1_shape_and_file_digests",before)
    producer_reference=(pin or {}).get("producer_reference") if isinstance(pin,dict) else {}
    compatibility_entry=producer_compat.PRODUCER_REVISION_COMPATIBILITY.get((producer_reference or {}).get("merge_commit"),{})
    refusal_aware=bool(compatibility_entry.get("generation_refusal_accounting"))
    before=len(problems)
    plan=parse_item((roles.get("plan") or [None])[0],"plan.json",problems) if roles else None
    if not isinstance(plan,dict): problems.append("plan: missing or invalid object")
    if isinstance(plan,dict): base.validate_plan(plan,problems,refusal_aware=refusal_aware)
    check("plan_v2_schema",before)
    if not isinstance(plan,dict) or len(problems)!=before:
        return result(problems,checks,False),1
    digest=base.plan_digest(plan)
    reports={}; valid_report_cohorts=set()
    before=len(problems)
    for item in report_items:
        doc=parse_item(item,item["path"],problems)
        if not isinstance(doc,dict): continue
        report_before=len(problems)
        base.validate_report_shape(doc,problems,refusal_aware=refusal_aware)
        cohort=doc.get("cohort")
        if cohort not in base.COHORT_NAMES: problems.append(f"{item['path']}: report cohort unknown")
        elif cohort in reports: problems.append(f"bundle: duplicate report cohort {cohort}")
        else: reports[cohort]=(item,doc)
        if doc.get("evaluation_plan_digest")!=digest: problems.append(f"{item['path']}: report does not bind frozen plan digest")
        if len(problems)==report_before: valid_report_cohorts.add(cohort)
    check("report_collection_cohort_uniqueness",before)
    plan_cohorts=set((plan.get("cohorts") or {}).keys())
    refused_rows=set(((plan.get("candidate_generation") or {}).get("refused_rows")) or []) if refusal_aware else set()
    measurable_plan_cohorts=set()
    for cohort_name,cohort_doc in (plan.get("cohorts") or {}).items():
        keys={base.cohort_key(item) for item in (cohort_doc or {}).get("keys") or [] if base.cohort_key(item)}
        if keys-refused_rows:
            measurable_plan_cohorts.add(cohort_name)
    if valid_report_cohorts!=measurable_plan_cohorts:
        problems.append(f"reports: valid report cohorts do not exactly match measurable frozen plan cohorts under refusal-aware accounting; missing={sorted(measurable_plan_cohorts-valid_report_cohorts)} unexpected={sorted(valid_report_cohorts-measurable_plan_cohorts)} — partial measurement is never verified")

    records=[]; valid_records={}
    before=len(problems)
    for item in roles.get("invalidation_record",[]):
        obj=parse_item(item,item["path"],problems)
        rp=[]; validate_record(obj,rp,item["path"]) if isinstance(obj,dict) else problems.append(f"{item['path']}: invalidation record object required")
        problems.extend(rp); records.append((item,obj))
        if isinstance(obj,dict) and not rp and obj.get("evaluation_plan_digest")==digest and obj.get("trigger_verbatim") in set((plan.get("post_outcome_invalidation") or {}).get("rules") or []): valid_records[sha(item["bytes"])]=(item,obj)
    demoted=bool(valid_records)
    check("invalidation_record_shape_and_plan_binding",before)

    before=len(problems)
    for item,obj in records:
        if isinstance(obj,dict):
            if obj.get("evaluation_plan_digest")!=digest: problems.append(f"{item['path']}: record does not bind frozen plan digest")
            if obj.get("trigger_verbatim") not in set((plan.get("post_outcome_invalidation") or {}).get("rules") or []): problems.append(f"{item['path']}: trigger_verbatim is not an exact frozen invalidation rule")
            ev=obj.get("evidence_reference") if isinstance(obj.get("evidence_reference"),dict) else {}; target=artifacts.get(ev.get("reference")) if isinstance(ev.get("reference"),str) else None
            if target is None: problems.append(f"{item['path']}: evidence_reference bytes absent")
            elif sha(target["bytes"])!=ev.get("sha256"): problems.append(f"{item['path']}: evidence_reference sha256 mismatch")
    check("invalidation_record_evidence_bytes",before)

    manifest_item=(roles.get("measurement_manifest") or [None])[0]
    before=len(problems)
    manifest=parse_item(manifest_item,"measurement manifest",problems) if manifest_item else None
    if manifest_item is None:
        problems.append("measurement_manifest: absent — measurement incomplete, never verified; invalidation scan continues")
    elif isinstance(manifest,dict):
        validate_manifest(manifest,problems)
    check("measurement_manifest_shape",before)

    before=len(problems)
    if isinstance(manifest,dict):
        if manifest.get("evaluation_plan_digest")!=digest: problems.append("manifest: does not bind frozen plan digest")
        pe=plan.get("measurement_executor") or {}; me=manifest.get("executor_identity") or {}
        if pe.get("mode")=="synthetic_no_measurement": problems.append("manifest: synthetic_no_measurement plan cannot bind a completion manifest")
        elif pe.get("mode")=="pinned_binary" and (me.get("pin_status")!="pinned" or me.get("binary_sha256")!=pe.get("binary_sha256") or me.get("source_commit")!=pe.get("source_commit") or me.get("binary_version")!=pe.get("version")):
            problems.append("manifest: executor identity does not exactly match frozen pinned executor")
        log=manifest.get("artifact_access_log") if isinstance(manifest.get("artifact_access_log"),list) else []
        for i,e in enumerate(log):
            if not isinstance(e,dict): continue
            ref=e.get("artifact_reference"); item=artifacts.get(ref) if isinstance(ref,str) else None
            if item is None: problems.append(f"manifest.artifact_access_log[{i}]: strict resolution failed — artifact reference absent from bundle")
            elif sha(item["bytes"])!=e.get("artifact_sha256"): problems.append(f"manifest.artifact_access_log[{i}]: artifact_sha256 does not recompute from resolved bytes")
        measured=manifest.get("cohorts_measured") if isinstance(manifest.get("cohorts_measured"),list) else []
        key_to_cohort={}
        for cohort,cd in (plan.get("cohorts") or {}).items():
            for keyobj in (cd or {}).get("keys") or []:
                rendered=base.cohort_key(keyobj)
                if rendered: key_to_cohort[rendered]=cohort
        candidate_refs={cohort:set() for cohort in plan_cohorts}; ref_to_cohort={}
        candidate_manifest_reference=((plan.get("candidate_generation") or {}).get("candidate_bytes") or {}).get("manifest_reference")
        candidate_manifest_item=artifacts.get(candidate_manifest_reference)
        candidate_manifest=base.parse_strict(candidate_manifest_item["bytes"],"candidate manifest",problems) if candidate_manifest_item else None
        if isinstance(candidate_manifest,dict) and isinstance(candidate_manifest.get("entries"),list):
            for entry in candidate_manifest["entries"]:
                if not isinstance(entry,dict): continue
                rendered=base.cohort_key(entry.get("cohort_key")); ref=entry.get("artifact_reference"); cohort=key_to_cohort.get(rendered)
                if rendered and isinstance(ref,str) and cohort:
                    candidate_refs.setdefault(cohort,set()).add(ref); ref_to_cohort[ref]=cohort
        for i,e in enumerate(log):
            if not isinstance(e,dict) or e.get("access_phase")!="measurement": continue
            actual=ref_to_cohort.get(e.get("artifact_reference")) if isinstance(e.get("artifact_reference"),str) else None; declared=e.get("cohort_scope")
            if actual and declared in base.COHORT_NAMES and declared!=actual:
                problems.append(f"manifest.artifact_access_log[{i}]: declared cohort_scope {declared} does not match resolved candidate cohort {actual}")
        for cohort in measured:
            covered=isinstance(cohort,str) and any(
                isinstance(e,dict)
                and e.get("access_phase")=="measurement"
                and e.get("cohort_scope")==cohort
                and e.get("artifact_reference") in candidate_refs.get(cohort,set())
                for e in log
            )
            if cohort in base.COHORT_NAMES and not covered: problems.append(f"manifest.artifact_access_log: no measurement-phase per-cohort candidate reference coverage for {cohort}; all-scope entries never count as cohort coverage")
        if all(isinstance(c,str) for c in measured) and set(measured)!=measurable_plan_cohorts:
            problems.append(f"manifest.cohorts_measured: does not exactly match measurable frozen plan cohorts under refusal-aware accounting; missing_plan_cohorts={sorted(measurable_plan_cohorts-set(measured))} unexpected_measured={sorted(set(measured)-measurable_plan_cohorts)} — partial measurement is never verified")
        pre=any(isinstance(e,dict) and e.get("access_phase")=="pre_measurement" and e.get("cohort_scope") in ("held_out","all") for e in log)
        decl=manifest.get("invalidation_declaration") if isinstance(manifest.get("invalidation_declaration"),dict) else {}
        if pre and decl.get("invalidation_occurred") is False: problems.append("manifest: pre-measurement held_out/all access contradicts false invalidation declaration")
        if pre and not any(obj.get("trigger_verbatim")==HELD_OUT_RULE for _,obj in valid_records.values()): problems.append("manifest: pre-measurement held_out/all access requires valid exact-rule invalidation record")
        if decl.get("invalidation_occurred") is False and valid_records: problems.append("manifest: false invalidation declaration contradicted by valid plan-bound record")
        if decl.get("invalidation_occurred") is True and isinstance(decl.get("record_digests"),list) and all(isinstance(d,str) for d in decl.get("record_digests")) and set(decl.get("record_digests"))!=set(valid_records): problems.append("manifest: declared invalidation record digest set does not exactly equal valid plan-bound bundle records")
        if all(isinstance(c,str) for c in measured) and set(measured)!=valid_report_cohorts: problems.append(f"manifest.cohorts_measured: does not exactly match valid bundle report cohorts; missing_reports={sorted(set(measured)-valid_report_cohorts)} unexpected_reports={sorted(valid_report_cohorts-set(measured))}")
    check("manifest_cross_binding_access_and_cohorts",before)

    before=len(problems)
    base.validate_iteration1_bindings(plan,artifacts,problems)
    refusal_keys=base.validate_refusals_chain(plan,artifacts,problems) if refusal_aware else set()
    for cohort,(item,doc) in sorted(reports.items()):
        base.validate_cross(doc,plan,problems,refusal_aware=refusal_aware)
        base.validate_candidate_chain(plan,doc,artifacts,problems,refusal_aware=refusal_aware,refused_keys=refusal_keys)
        base.validate_witness_artifacts(doc,plan,artifacts,problems,strict_real=pin.get("synthetic_fixture") is False)
        base.validate_row_evidence_bytes(doc,artifacts,problems)
    check("all_report_rows_candidate_baseline_witness_bytes",before)

    before=len(problems)
    synthetic=pin.get("synthetic_fixture")
    for cohort,(item,doc) in reports.items():
        if synthetic is True and doc.get("synthetic") is not True: problems.append(f"{item['path']}: synthetic bundle reports must be explicitly synthetic")
        if synthetic is False and doc.get("synthetic") is not False: problems.append(f"{item['path']}: real-shaped bundle reports require synthetic=false")
    for ref,item in artifacts.items():
        if synthetic is False and ref.startswith("synthetic://"): problems.append(f"artifact {ref}: real-shaped bundle rejects synthetic:// references")
        if item["bytes"].lstrip().startswith(b"{"):
            doc=base.parse_strict(item["bytes"],f"artifact {ref}",problems)
            if synthetic is True and isinstance(doc,dict) and "synthetic" in doc and doc.get("synthetic") is not True: problems.append(f"artifact {ref}: optional synthetic marker must be true in a synthetic bundle")
            if synthetic is False and isinstance(doc,dict) and "synthetic" in doc: problems.append(f"artifact {ref}: real-shaped artifact contains synthetic marker")
    check("bundle_declared_class_consistency",before)
    return result(problems,checks,demoted),0 if not problems and not demoted else 1


def main():
    ap=argparse.ArgumentParser(); ap.add_argument("bundle",nargs="?",type=Path,default=DEFAULT_BUNDLE); a=ap.parse_args()
    r,c=recheck(a.bundle); print(json.dumps(r,ensure_ascii=False,indent=2)); return c
if __name__=="__main__": sys.exit(main())
