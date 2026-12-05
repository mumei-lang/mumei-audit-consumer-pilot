import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import recheck_iteration2_generation_evidence as rg
import recheck_iteration2_v2_evidence_v1 as rv

SRC = Path(__file__).resolve().parents[1] / "evidence" / "iteration2-v2-full-protocol-synthetic"

def clone(tmp_path):
    dst=tmp_path/"bundle"; shutil.copytree(SRC,dst); return dst

def load(b,rel): return json.loads((b/rel).read_text())
def save(b,rel,obj): (b/rel).write_text(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":")))
def sha(data): return hashlib.sha256(data).hexdigest()
def repin(b):
    pin=load(b,"PINNED_SOURCE.json")
    for e in pin["files"]: e["sha256"]=sha((b/e["path"]).read_bytes())
    save(b,"PINNED_SOURCE.json",pin)
def run(b): return rv.recheck(b)
def problems(r): return " | ".join(r["problems"])
def refresh_plan_binding(b):
    plan=load(b,"plan.json"); plan["plan_digest"]=rv.base.plan_digest(plan); save(b,"plan.json",plan); d=plan["plan_digest"]
    for p in (b/"artifacts").glob("vacuity_*.json"):
        v=load(b,str(p.relative_to(b))); v["plan_digest"]=d; save(b,str(p.relative_to(b)),v)
    pin=load(b,"PINNED_SOURCE.json"); artifact_paths={e.get("reference"):e["path"] for e in pin["files"] if e["role"]=="artifact"}
    def artefact_bytes(ref): return (b/artifact_paths[ref]).read_bytes()
    for p in b.glob("report.*.json"):
        r=load(b,str(p.relative_to(b))); r["evaluation_plan_digest"]=d
        for row in r.get("rows",[]):
            for ev in row.get("evidence_artifacts",[]):
                if ev.get("reference") in artifact_paths: ev["sha256"]=sha(artefact_bytes(ev["reference"]))
            if row.get("evidence_artifacts"):
                row["vacuity_control_evidence"]["artifact_digest"]=row["evidence_artifacts"][0]["sha256"]
                row["baseline_witness_retention"]["artifact_digest"]=row["evidence_artifacts"][1]["sha256"]
        save(b,str(p.relative_to(b)),r)
    if (b/"measurement_manifest.json").exists():
        m=load(b,"measurement_manifest.json"); m["evaluation_plan_digest"]=d; save(b,"measurement_manifest.json",m)
    repin(b)
def remove_file_entry(b,path):
    pin=load(b,"PINNED_SOURCE.json"); pin["files"]=[e for e in pin["files"] if e["path"]!=path]; save(b,"PINNED_SOURCE.json",pin)
    if (b/path).exists(): (b/path).unlink()
    repin(b)
def write_record(b,name="invalidation_record.json",trigger=rv.HELD_OUT_RULE):
    plan=load(b,"plan.json"); ev=b/"artifacts"/"invalidation_evidence.json"
    obj={"schema_version":rv.RECORD_SCHEMA,"evaluation_plan_digest":plan["plan_digest"],"trigger_verbatim":trigger,"trigger_source":"synthetic rehearsal scan","trigger_scope":{"cohorts":["held_out"],"entire_measurement":False},"invalidation_effect":"entire_measurement","evidence_reference":{"reference":"synthetic://invalidation-evidence","sha256":sha(ev.read_bytes())},"actor_identity":"synthetic rehearsal actor","declared_timestamp":"synthetic timestamp","trust_boundary":rv.RECORD_TRUST_BOUNDARY,"salvage_performed":False}
    save(b,name,obj); pin=load(b,"PINNED_SOURCE.json"); pin["files"].append({"path":name,"role":"invalidation_record","sha256":sha((b/name).read_bytes())}); save(b,"PINNED_SOURCE.json",pin); repin(b)
    return obj,sha((b/name).read_bytes())
def add_pre_measurement_access(b,cohort="held_out"):
    m=load(b,"measurement_manifest.json"); src=next(e for e in m["artifact_access_log"] if e["cohort_scope"]==cohort)
    m["artifact_access_log"].append({"script_identity":"synthetic-measurement-rehearsal@v0","artifact_reference":src["artifact_reference"],"artifact_sha256":src["artifact_sha256"],"cohort_scope":cohort,"access_phase":"pre_measurement"})
    save(b,"measurement_manifest.json",m); repin(b)



def walk_refs(value,target_scheme):
    if isinstance(value,str): return target_scheme + value[len("synthetic://"):] if value.startswith("synthetic://") else value
    if isinstance(value,list): return [walk_refs(x,target_scheme) for x in value]
    if isinstance(value,dict): return {k:walk_refs(v,target_scheme) for k,v in value.items()}
    return value

def convert_reference_scheme(b,target_scheme,strip_markers=False,reports_real=False):
    pin=load(b,"PINNED_SOURCE.json")
    artifact_paths=[e["path"] for e in pin["files"] if e["role"]=="artifact"]
    for rel in artifact_paths:
        obj=walk_refs(load(b,rel),target_scheme)
        if strip_markers and isinstance(obj,dict): obj.pop("synthetic",None)
        save(b,rel,obj)
    path_by_ref={}
    for e in pin["files"]:
        if e["role"]=="artifact": path_by_ref[target_scheme+e["reference"][len("synthetic://"):]]=e["path"]
    def artefact_bytes(ref): return (b/path_by_ref[ref]).read_bytes()
    cmobj=load(b,"artifacts/candidate_manifest.json")
    for entry in cmobj["entries"]:
        data=artefact_bytes(entry["artifact_reference"]); entry["sha256"]=sha(data); entry["byte_count"]=len(data)
    save(b,"artifacts/candidate_manifest.json",cmobj)
    plan=walk_refs(load(b,"plan.json"),target_scheme)
    generation=plan["candidate_generation"]; cm=(b/"artifacts"/"candidate_manifest.json").read_bytes()
    generation["candidate_bytes"]["manifest_digest"]=sha(cm); generation["candidate_bytes"]["byte_count"]=len(cm)
    generation["policy_document"]["sha256"]=sha(artefact_bytes(generation["policy_document"]["reference"]))
    if isinstance(generation.get("refusals"),dict):
        refusal_bytes=artefact_bytes(generation["refusals"]["reference"])
        generation["refusals"]["sha256"]=sha(refusal_bytes); generation["refusals"]["byte_count"]=len(refusal_bytes)
    for cohort in plan["cohorts"].values(): cohort["baseline_labels_binding"]["sha256"]=sha(artefact_bytes(cohort["baseline_labels_binding"]["artifact_reference"]))
    plan["plan_digest"]=rv.base.plan_digest(plan); save(b,"plan.json",plan)
    for vp in (b/"artifacts").glob("vacuity_*.json"):
        rel=str(vp.relative_to(b)); vac=load(b,rel); vac["plan_digest"]=plan["plan_digest"]; save(b,rel,vac)
    manifest_entries={f"{e['cohort_key']['id']}/run{e['cohort_key']['run']}":e for e in load(b,"artifacts/candidate_manifest.json")["entries"]}
    for rp in b.glob("report.*.json"):
        rel=str(rp.relative_to(b)); rep=walk_refs(load(b,rel),target_scheme); rep["synthetic"]=not reports_real; rep["evaluation_plan_digest"]=plan["plan_digest"]
        for row in rep["rows"]:
            key=f"{row['cohort_key']['id']}/run{row['cohort_key']['run']}"; entry=manifest_entries[key]
            row["candidate_artifact"]={"reference":entry["artifact_reference"],"sha256":entry["sha256"]}
            for ev in row["evidence_artifacts"]: ev["sha256"]=sha(artefact_bytes(ev["reference"]))
            row["vacuity_control_evidence"]["artifact_digest"]=row["evidence_artifacts"][0]["sha256"]
            row["baseline_witness_retention"]["artifact_digest"]=row["evidence_artifacts"][1]["sha256"]
        save(b,rel,rep)
    mm=walk_refs(load(b,"measurement_manifest.json"),target_scheme); mm["evaluation_plan_digest"]=plan["plan_digest"]
    for entry in mm["artifact_access_log"]: entry["artifact_sha256"]=sha(artefact_bytes(entry["artifact_reference"]))
    save(b,"measurement_manifest.json",mm)
    pin=walk_refs(pin,target_scheme); save(b,"PINNED_SOURCE.json",pin); repin(b)

def make_real_shaped(b):
    convert_reference_scheme(b,"evidence://",strip_markers=True,reports_real=True)
    pin=load(b,"PINNED_SOURCE.json"); pin["synthetic_fixture"]=False; pin["boundary"]=rv.base.REAL_SHAPED_BUNDLE_BOUNDARY; save(b,"PINNED_SOURCE.json",pin); repin(b)

def make_artifact_scheme_synthetic(b):
    convert_reference_scheme(b,"artifact://")



def make_one_row_refused(b):
    key={"id":"PY03-D05","run":1}; rendered="PY03-D05/run1"
    plan=load(b,"plan.json"); cg=plan["candidate_generation"]
    cg["refused_rows"]=[rendered]
    pin=load(b,"PINNED_SOURCE.json")
    ref_entry=next(e for e in pin["files"] if e.get("reference")==cg["refusals"]["reference"])
    ref_obj=load(b,ref_entry["path"])
    ref_obj["entries"]=[{"cohort_key":dict(key),"fail_bytes_sha256":"1"*64,"byte_count":4,"rejection_record":"model declared FAIL — model-refusal rejection under the prompt escape hatch, not a parse failure"}]
    save(b,ref_entry["path"],ref_obj); ref_bytes=(b/ref_entry["path"]).read_bytes()
    cg["refusals"]["sha256"]=sha(ref_bytes); cg["refusals"]["byte_count"]=len(ref_bytes)
    cm_path="artifacts/candidate_manifest.json"; cm=load(b,cm_path)
    cm["entries"]=[e for e in cm["entries"] if e["cohort_key"]!=key]
    save(b,cm_path,cm); cm_bytes=(b/cm_path).read_bytes()
    cg["candidate_bytes"]["manifest_digest"]=sha(cm_bytes); cg["candidate_bytes"]["byte_count"]=len(cm_bytes)
    save(b,"plan.json",plan)
    (b/"report.training.json").unlink()
    pin["files"]=[e for e in pin["files"] if e["path"]!="report.training.json"]
    save(b,"PINNED_SOURCE.json",pin)
    m=load(b,"measurement_manifest.json"); m["cohorts_measured"]=[c for c in m["cohorts_measured"] if c!="training"]
    m["artifact_access_log"]=[e for e in m["artifact_access_log"] if e.get("cohort_scope")!="training"]
    save(b,"measurement_manifest.json",m)
    refresh_plan_binding(b)
    return rendered




def make_all_rows_refused(b):
    plan=load(b,"plan.json"); cg=plan["candidate_generation"]
    rendered=[]
    for cohort in plan["cohorts"].values():
        for key in cohort["keys"]: rendered.append(f"{key['id']}/run{key['run']}")
    cg["refused_rows"]=sorted(rendered)
    pin=load(b,"PINNED_SOURCE.json")
    ref_entry=next(e for e in pin["files"] if e.get("reference")==cg["refusals"]["reference"])
    entries=[]
    for keyobj in [k for cohort in plan["cohorts"].values() for k in cohort["keys"]]:
        entries.append({"cohort_key":dict(keyobj),"fail_bytes_sha256":"1"*64,"byte_count":4,"rejection_record":"model declared FAIL — model-refusal rejection under the prompt escape hatch, not a parse failure"})
    ref_obj=load(b,ref_entry["path"]); ref_obj["entries"]=entries; save(b,ref_entry["path"],ref_obj)
    ref_bytes=(b/ref_entry["path"]).read_bytes(); cg["refusals"]["sha256"]=sha(ref_bytes); cg["refusals"]["byte_count"]=len(ref_bytes)
    cm_path="artifacts/candidate_manifest.json"; cm=load(b,cm_path); cm["entries"]=[]; save(b,cm_path,cm)
    cm_bytes=(b/cm_path).read_bytes(); cg["candidate_bytes"]["manifest_digest"]=sha(cm_bytes); cg["candidate_bytes"]["byte_count"]=len(cm_bytes)
    save(b,"plan.json",plan)
    for rp in b.glob("report.*.json"): rp.unlink()
    pin["files"]=[e for e in pin["files"] if e["role"]!="report"]; save(b,"PINNED_SOURCE.json",pin)
    m=load(b,"measurement_manifest.json"); m["cohorts_measured"]=[]; m["artifact_access_log"]=[]; save(b,"measurement_manifest.json",m)
    refresh_plan_binding(b)


def row_evidence_reference(b):
    pin=load(b,"PINNED_SOURCE.json")
    return next(e["reference"] for e in pin["files"] if e["role"]=="artifact" and "/row-evidence/" in e["reference"])

def refresh_row_evidence_reference(b,ref):
    pin=load(b,"PINNED_SOURCE.json"); entry=next(e for e in pin["files"] if e["role"]=="artifact" and e["reference"]==ref)
    digest=sha((b/entry["path"]).read_bytes())
    for rp in b.glob("report.*.json"):
        rel=str(rp.relative_to(b)); rep=load(b,rel)
        for row in rep["rows"]:
            for ev in row["evidence_artifacts"]:
                if ev["reference"]==ref: ev["sha256"]=digest
        save(b,rel,rep)
    m=load(b,"measurement_manifest.json")
    for entry in m["artifact_access_log"]:
        if entry["artifact_reference"]==ref: entry["artifact_sha256"]=digest
    save(b,"measurement_manifest.json",m); repin(b)

def test_positive_full_protocol_four_cohorts_verified():
    r,c=run(SRC); assert c==0 and r["outcome"]=="verified" and r["wholesale_invalidation_demotion"] is False
    assert "semantic appropriateness of candidate artifacts" in " ".join(r["producer_declared_not_consumer_verified"])
    assert "not machine-encoded" not in json.dumps(r)
    assert "per_cohort" not in r


def test_test_generated_real_shaped_bundle_positive(tmp_path):
    b=clone(tmp_path); make_real_shaped(b)
    r,c=run(b); assert c==0 and r["outcome"]=="verified", problems(r)


def test_real_shaped_pin_with_synthetic_internals_rejected(tmp_path):
    b=clone(tmp_path); pin=load(b,"PINNED_SOURCE.json"); pin["synthetic_fixture"]=False; pin["boundary"]=rv.base.REAL_SHAPED_BUNDLE_BOUNDARY; save(b,"PINNED_SOURCE.json",pin); repin(b)
    r,c=run(b); assert c==1 and "real-shaped bundle rejects synthetic:// references" in problems(r)


def test_synthetic_bundle_artifact_scheme_reference_accepted(tmp_path):
    b=clone(tmp_path); make_artifact_scheme_synthetic(b)
    r,c=run(b); assert c==0 and r["outcome"]=="verified", problems(r)


def test_synthetic_marker_missing_allowed_when_primary_classes_consistent(tmp_path):
    b=clone(tmp_path); ref=row_evidence_reference(b); pin=load(b,"PINNED_SOURCE.json"); entry=next(e for e in pin["files"] if e["role"]=="artifact" and e["reference"]==ref); obj=load(b,entry["path"]); obj.pop("synthetic",None); save(b,entry["path"],obj); refresh_row_evidence_reference(b,ref)
    r,c=run(b); assert c==0 and r["outcome"]=="verified", problems(r)


def test_synthetic_marker_false_rejected(tmp_path):
    b=clone(tmp_path); ref=row_evidence_reference(b); pin=load(b,"PINNED_SOURCE.json"); entry=next(e for e in pin["files"] if e["role"]=="artifact" and e["reference"]==ref); obj=load(b,entry["path"]); obj["synthetic"]=False; save(b,entry["path"],obj); refresh_row_evidence_reference(b,ref)
    r,c=run(b); assert c==1 and "optional synthetic marker must be true" in problems(r)


def test_real_shaped_artifact_synthetic_key_rejected(tmp_path):
    b=clone(tmp_path); make_real_shaped(b); ref=row_evidence_reference(b); pin=load(b,"PINNED_SOURCE.json"); entry=next(e for e in pin["files"] if e["role"]=="artifact" and e["reference"]==ref); obj=load(b,entry["path"]); obj["synthetic"]=False; save(b,entry["path"],obj); refresh_row_evidence_reference(b,ref)
    r,c=run(b); assert c==1 and "real-shaped artifact contains synthetic marker" in problems(r)


def test_json_marker_consistency_does_not_depend_on_file_extension(tmp_path):
    b=clone(tmp_path); ref=row_evidence_reference(b); pin=load(b,"PINNED_SOURCE.json"); entry=next(e for e in pin["files"] if e["role"]=="artifact" and e["reference"]==ref); old=entry["path"]; entry["path"]="artifacts/row_evidence_without_extension"; shutil.move(b/old,b/entry["path"]); save(b,"PINNED_SOURCE.json",pin); obj=load(b,entry["path"]); obj["synthetic"]=False; save(b,entry["path"],obj); refresh_row_evidence_reference(b,ref)
    r,c=run(b); assert c==1 and "optional synthetic marker must be true" in problems(r)


def test_partial_measurement_matching_reports_and_manifest_still_rejected(tmp_path):
    b=clone(tmp_path)
    for rel in ("report.confirmatory.json","report.held_out.json","report.auxiliary.json"): remove_file_entry(b,rel)
    m=load(b,"measurement_manifest.json"); m["cohorts_measured"]=["training"]; m["artifact_access_log"]=[e for e in m["artifact_access_log"] if e["cohort_scope"]=="training"]; save(b,"measurement_manifest.json",m); repin(b)
    r,c=run(b); assert c==1 and "partial measurement is never verified" in problems(r)


def test_access_cohort_scope_spoofed_by_other_candidate_rejected(tmp_path):
    b=clone(tmp_path); m=load(b,"measurement_manifest.json"); entries={e["cohort_scope"]:e for e in m["artifact_access_log"]}; training=entries["training"].copy(); entries["held_out"]["artifact_reference"]=training["artifact_reference"]; entries["held_out"]["artifact_sha256"]=training["artifact_sha256"]; save(b,"measurement_manifest.json",m); repin(b)
    r,c=run(b); assert c==1 and "does not match resolved candidate cohort" in problems(r) and "per-cohort candidate reference coverage for held_out" in problems(r)


def test_all_scope_never_counts_as_cohort_coverage(tmp_path):
    b=clone(tmp_path); m=load(b,"measurement_manifest.json")
    for e in m["artifact_access_log"]: e["cohort_scope"]="all"
    save(b,"measurement_manifest.json",m); repin(b)
    r,c=run(b); assert c==1 and "all-scope entries never count as cohort coverage" in problems(r)

def test_missing_report_cohort_mismatch(tmp_path):
    b=clone(tmp_path); remove_file_entry(b,"report.training.json")
    r,c=run(b); assert c==1 and "missing_reports=['training']" in problems(r)


def test_extra_report_cohort_mismatch(tmp_path):
    b=clone(tmp_path); m=load(b,"measurement_manifest.json"); m["cohorts_measured"].remove("training"); save(b,"measurement_manifest.json",m); repin(b)
    r,c=run(b); assert c==1 and "unexpected_reports=['training']" in problems(r)


def test_duplicate_report_cohort_rejected(tmp_path):
    b=clone(tmp_path); shutil.copy(b/"report.training.json",b/"report.auxiliary.json"); repin(b)
    r,c=run(b); assert c==1 and "duplicate report cohort training" in problems(r)


def test_valid_invalidation_record_wholesale_demotion(tmp_path):
    b=clone(tmp_path); __obj,digest=write_record(b); m=load(b,"measurement_manifest.json"); m["invalidation_declaration"]={"invalidation_occurred":True,"record_digests":[digest]}; save(b,"measurement_manifest.json",m); repin(b)
    r,c=run(b); assert c==1 and r["outcome"]=="not_established" and r["wholesale_invalidation_demotion"] is True and r["consumer_verified"]==[] and "per_cohort" not in r


def test_abort_without_manifest_still_scans_record_and_demotes(tmp_path):
    b=clone(tmp_path); _obj,_digest=write_record(b); remove_file_entry(b,"measurement_manifest.json")
    r,c=run(b); assert c==1 and r["wholesale_invalidation_demotion"] is True and "measurement incomplete" in problems(r) and r["outcome"]=="not_established"


def test_false_declaration_with_valid_record_rejected(tmp_path):
    b=clone(tmp_path); write_record(b)
    r,c=run(b); assert c==1 and "false invalidation declaration contradicted" in problems(r)


def test_true_declaration_missing_digest_rejected(tmp_path):
    b=clone(tmp_path); m=load(b,"measurement_manifest.json"); m["invalidation_declaration"]={"invalidation_occurred":True,"record_digests":[]}; save(b,"measurement_manifest.json",m); repin(b)
    r,c=run(b); assert c==1 and "true requires record_digests" in problems(r)


def test_true_declaration_wrong_digest_rejected(tmp_path):
    b=clone(tmp_path); write_record(b); m=load(b,"measurement_manifest.json"); m["invalidation_declaration"]={"invalidation_occurred":True,"record_digests":["0"*64]}; save(b,"measurement_manifest.json",m); repin(b)
    r,c=run(b); assert c==1 and "digest set does not exactly equal" in problems(r)


def test_wrong_trigger_rule_rejected(tmp_path):
    b=clone(tmp_path); write_record(b,trigger="invented invalidation rule")
    r,c=run(b); assert c==1 and "not an exact frozen invalidation rule" in problems(r) and r["wholesale_invalidation_demotion"] is False


def test_pre_measurement_heldout_false_positive_baseline():
    _r,c=run(SRC); assert c==0 and not any(e["access_phase"]=="pre_measurement" for e in load(SRC,"measurement_manifest.json")["artifact_access_log"])


def test_pre_measurement_heldout_access_false_declaration_rejected(tmp_path):
    b=clone(tmp_path); add_pre_measurement_access(b)
    r,c=run(b); assert c==1 and "contradicts false invalidation declaration" in problems(r)


def test_pre_measurement_heldout_access_with_record_demotes(tmp_path):
    b=clone(tmp_path); add_pre_measurement_access(b); _obj,digest=write_record(b); m=load(b,"measurement_manifest.json"); m["invalidation_declaration"]={"invalidation_occurred":True,"record_digests":[digest]}; save(b,"measurement_manifest.json",m); repin(b)
    r,c=run(b); assert c==1 and r["wholesale_invalidation_demotion"] is True and "requires valid exact-rule" not in problems(r)


def test_access_unresolvable_reference_rejected(tmp_path):
    b=clone(tmp_path); m=load(b,"measurement_manifest.json"); m["artifact_access_log"][0]["artifact_reference"]="synthetic://missing"; save(b,"measurement_manifest.json",m); repin(b)
    r,c=run(b); assert c==1 and "strict resolution failed" in problems(r)


def test_iteration2_measurement_and_generation_lanes_pin_same_producer_revision():
    assert rv.PRODUCER_REFERENCE_COMMIT == rg.PRODUCER_REFERENCE_COMMIT
    measurement_pin = load(SRC, "PINNED_SOURCE.json")["producer_reference"]
    generation_root = SRC.parent / "iteration2-generation-synthetic"
    generation_pin = json.loads((generation_root / "PINNED_SOURCE.json").read_text())["producer_reference"]
    for pin in (measurement_pin, generation_pin):
        assert pin["repository"] == "mumei-lang/mumei-demo"
        # Historical fixture bundles stay valid while the registry advances: membership in the
        # explicit compatibility registry, not currency, is what lane validation requires.
        assert pin["merge_commit"] in rv.PRODUCER_REVISION_COMPATIBILITY


def test_access_digest_mismatch_rejected(tmp_path):
    b=clone(tmp_path); m=load(b,"measurement_manifest.json"); m["artifact_access_log"][0]["artifact_sha256"]="0"*64; save(b,"measurement_manifest.json",m); repin(b)
    r,c=run(b); assert c==1 and "does not recompute from resolved bytes" in problems(r)


def test_manifest_executor_mismatch_rejected(tmp_path):
    b=clone(tmp_path); m=load(b,"measurement_manifest.json"); m["executor_identity"]["binary_sha256"]="0"*64; save(b,"measurement_manifest.json",m); repin(b)
    r,c=run(b); assert c==1 and "executor identity does not exactly match" in problems(r)


def test_synthetic_plan_binding_rejected(tmp_path):
    b=clone(tmp_path); p=load(b,"plan.json"); p["measurement_executor"]={"mode":"synthetic_no_measurement"}; p["candidate_generation"]["provenance"]={"class":"synthetic"}; p["candidate_generation"]["policy_document"]=None; save(b,"plan.json",p); refresh_plan_binding(b)
    r,c=run(b); assert c==1 and "synthetic_no_measurement plan cannot bind" in problems(r)


def test_candidate_chain_mismatch_in_any_report_pollutes_single_verdict(tmp_path):
    b=clone(tmp_path); rel="report.held_out.json"; rep=load(b,rel); rep["rows"][0]["candidate_artifact"]["sha256"]="0"*64; save(b,rel,rep); repin(b)
    r,c=run(b); assert c==1 and r["outcome"]=="not_established" and r["consumer_verified"]==[] and "does not exactly match manifest entry" in problems(r) and "per_cohort" not in r


def test_invalidation_evidence_digest_mismatch_rejected(tmp_path):
    b=clone(tmp_path); write_record(b); (b/"artifacts"/"invalidation_evidence.json").write_text("changed"); repin(b)
    r,c=run(b); assert c==1 and "evidence_reference sha256 mismatch" in problems(r)


def test_pin_synthetic_fixture_must_be_boolean(tmp_path):
    b=clone(tmp_path); pin=load(b,"PINNED_SOURCE.json"); pin["synthetic_fixture"]=None; save(b,"PINNED_SOURCE.json",pin); repin(b)
    r,c=run(b); assert c==1 and "synthetic_fixture: boolean required" in problems(r)


def test_nonobject_invalidation_record_fails_closed_without_crash(tmp_path):
    b=clone(tmp_path); save(b,"invalidation_record.json",[]); pin=load(b,"PINNED_SOURCE.json"); pin["files"].append({"path":"invalidation_record.json","role":"invalidation_record","sha256":sha((b/"invalidation_record.json").read_bytes())}); save(b,"PINNED_SOURCE.json",pin); repin(b)
    r,c=run(b); assert c==1 and "invalidation record object required" in problems(r)


def test_malformed_manifest_and_record_nested_types_fail_closed_without_crash(tmp_path):
    b=clone(tmp_path); m=load(b,"measurement_manifest.json"); m["invalidation_declaration"]=[]; save(b,"measurement_manifest.json",m)
    obj,_digest=write_record(b); obj["evidence_reference"]=[]; save(b,"invalidation_record.json",obj); repin(b)
    r,c=run(b); assert c==1 and "expected object" in problems(r)


def test_pin_synthetic_fixture_rejects_integer_coercion(tmp_path):
    b=clone(tmp_path); pin=load(b,"PINNED_SOURCE.json"); pin["synthetic_fixture"]=1; save(b,"PINNED_SOURCE.json",pin); repin(b)
    r,c=run(b); assert c==1 and "synthetic_fixture: boolean required" in problems(r)


def test_manifest_invalidation_occurred_rejects_integer_coercion(tmp_path):
    b=clone(tmp_path); m=load(b,"measurement_manifest.json"); m["invalidation_declaration"]["invalidation_occurred"]=1; save(b,"measurement_manifest.json",m); repin(b)
    r,c=run(b); assert c==1 and "invalidation_occurred: boolean required" in problems(r)


def test_pin_digest_mismatch_does_not_prevent_invalidation_scan(tmp_path):
    b=clone(tmp_path); write_record(b); (b/"artifacts"/"invalidation_evidence.json").write_text("changed")
    r,c=run(b); assert c==1 and "sha256 mismatch" in problems(r) and r["wholesale_invalidation_demotion"] is True


def test_nonstring_access_and_measured_entries_fail_closed_without_crash(tmp_path):
    b=clone(tmp_path); m=load(b,"measurement_manifest.json"); m["artifact_access_log"][0]["artifact_reference"]={"invented":"object"}; m["artifact_access_log"][0]["cohort_scope"]={"invented":"object"}; m["cohorts_measured"]=[{"invented":"object"}]; save(b,"measurement_manifest.json",m); repin(b)
    r,c=run(b); assert c==1 and "artifact_reference: required" in problems(r) and "cohort_scope: unknown" in problems(r)


def test_nonstring_file_role_fails_closed_without_crash(tmp_path):
    b=clone(tmp_path); pin=load(b,"PINNED_SOURCE.json"); target=next(e for e in pin["files"] if e["role"]=="report"); target["role"]=[]; save(b,"PINNED_SOURCE.json",pin); repin(b)
    r,c=run(b); assert c==1 and "role: unsupported" in problems(r)


def test_pin_boundary_exactness_fail_closed(tmp_path):
    b=clone(tmp_path); pin=load(b,"PINNED_SOURCE.json"); pin["boundary"]+=" and correctness evidence"; save(b,"PINNED_SOURCE.json",pin); repin(b)
    r,c=run(b); assert c==1 and "non-promotion boundary mismatch" in problems(r)


def test_invalid_plan_full_stops_before_invalidation_scan(tmp_path):
    b=clone(tmp_path); write_record(b); p=load(b,"plan.json"); p["schema_version"]="invented"; save(b,"plan.json",p); repin(b)
    r,c=run(b); assert c==1 and r["wholesale_invalidation_demotion"] is False and len(r["checks"])==2 and "unknown schema" in problems(r)


def test_plan_digest_mismatched_record_does_not_count_as_valid_demotion(tmp_path):
    b=clone(tmp_path); obj,_digest=write_record(b); obj["evaluation_plan_digest"]="0"*64; save(b,"invalidation_record.json",obj); repin(b)
    r,c=run(b); assert c==1 and r["wholesale_invalidation_demotion"] is False and "record does not bind frozen plan digest" in problems(r)


def test_unknown_producer_revision_rejected_measurement(tmp_path):
    b=clone(tmp_path); pin=load(b,"PINNED_SOURCE.json"); pin["producer_reference"]["merge_commit"]="0"*40; save(b,"PINNED_SOURCE.json",pin)
    r,c=run(b); assert c==1 and "unexpected producer revision" in problems(r)


def make_legacy_pre_refusal_shape(b):
    plan=load(b,"plan.json"); plan["candidate_generation"].pop("refusals",None); plan["candidate_generation"].pop("refused_rows",None)
    save(b,"plan.json",plan)
    for rp in b.glob("report.*.json"):
        rel=str(rp.relative_to(b)); report=load(b,rel); report["aggregation"].pop("generation_refused",None); save(b,rel,report)
    refresh_plan_binding(b)


def test_round2_producer_revision_accepted_by_compatibility_map(tmp_path):
    b=clone(tmp_path); make_legacy_pre_refusal_shape(b)
    pin=load(b,"PINNED_SOURCE.json"); pin["producer_reference"]["merge_commit"]="24cca20316d29d4ddd239e5f5dd8521ac33a62d1"; save(b,"PINNED_SOURCE.json",pin)
    r,c=run(b); assert c==0 and r["outcome"]=="verified", problems(r)


def test_revision_compatibility_entries_carry_schema_and_lane_profiles():
    assert rv.PRODUCER_REVISION_COMPATIBILITY is rg.PRODUCER_REVISION_COMPATIBILITY
    assert rv.PRODUCER_REFERENCE_COMMIT in rv.PRODUCER_REVISION_COMPATIBILITY
    assert "24cca20316d29d4ddd239e5f5dd8521ac33a62d1" in rv.PRODUCER_REVISION_COMPATIBILITY
    assert "d038aa4bcf4476b2d7a2139d0f671b546cbe90c9" in rv.PRODUCER_REVISION_COMPATIBILITY
    assert "d1fd6e2627c97cf595b2ed295545fe0c242f7b73" in rv.PRODUCER_REVISION_COMPATIBILITY
    assert "b3584cb7f30d663e596020c39f1681090656db3f" in rv.PRODUCER_REVISION_COMPATIBILITY
    assert rv.PRODUCER_REVISION_COMPATIBILITY["b3584cb7f30d663e596020c39f1681090656db3f"]["generation_refusal_accounting"] is True
    assert rv.PRODUCER_REVISION_COMPATIBILITY["53fa2d9d015d00f1fc0609c843c30b6fe6e48a97"]["generation_refusal_accounting"] is True
    assert rv.PRODUCER_REVISION_COMPATIBILITY["9abfe0383436e9d8cfc81c9bda637d55acd23eed"]["generation_refusal_accounting"] is True
    assert rv.PRODUCER_REVISION_COMPATIBILITY["e04a141e483e1a97e522137c5322db5f9afeb7b8"]["generation_refusal_accounting"] is True
    assert rv.PRODUCER_REVISION_COMPATIBILITY["24cca20316d29d4ddd239e5f5dd8521ac33a62d1"]["generation_refusal_accounting"] is False
    for entry in rv.PRODUCER_REVISION_COMPATIBILITY.values():
        assert entry["bundle_schema"] == rv.BUNDLE_SCHEMA == rg.BUNDLE_SCHEMA
        assert entry["measurement_validation_profile"] == "iteration2-v2-measurement-recheck/v1"
        assert entry["generation_validation_profile"] == "iteration2-generation-evidence-recheck/v0"


def test_refusal_aware_empty_refusals_positive_fixture_verified():
    r,c=run(SRC); assert c==0 and r["outcome"]=="verified"


def test_refusal_aware_nonempty_exact_accounting_positive(tmp_path):
    b=clone(tmp_path); rendered=make_one_row_refused(b)
    r,c=run(b); assert c==0 and r["outcome"]=="verified", problems(r)
    assert rendered


def test_refusals_artifact_digest_mismatch_fail_closed(tmp_path):
    b=clone(tmp_path); plan=load(b,"plan.json"); plan["candidate_generation"]["refusals"]["sha256"]="0"*64; save(b,"plan.json",plan); refresh_plan_binding(b)
    r,c=run(b); assert c==1 and "candidate_generation.refusals: sha256 mismatch" in problems(r)


def test_refusals_artifact_missing_bytes_fail_closed(tmp_path):
    b=clone(tmp_path); remove_file_entry(b,"artifacts/generation_refusals.json")
    r,c=run(b); assert c==1 and "referenced artifact bytes absent" in problems(r)


def test_measured_row_overlapping_generation_refused_fail_closed(tmp_path):
    b=clone(tmp_path); rendered=make_one_row_refused(b)
    # Re-admit the same row as measured/adopted after it was exactly refused.
    plan=load(b,"plan.json"); cm_path="artifacts/candidate_manifest.json"; cm=load(b,cm_path)
    original=load(SRC,cm_path); entry=next(e for e in original["entries"] if f"{e['cohort_key']['id']}/run{e['cohort_key']['run']}"==rendered)
    cm["entries"].append(entry); save(b,cm_path,cm); data=(b/cm_path).read_bytes()
    plan["candidate_generation"]["candidate_bytes"]["manifest_digest"]=sha(data); plan["candidate_generation"]["candidate_bytes"]["byte_count"]=len(data)
    save(b,"plan.json",plan); refresh_plan_binding(b)
    r,c=run(b); assert c==1 and "overlap generation-refused keys" in problems(r)


def test_refused_row_unknown_to_plan_fail_closed(tmp_path):
    b=clone(tmp_path); plan=load(b,"plan.json"); plan["candidate_generation"]["refused_rows"]=["ZZ99-D99/run1"]
    ref_entry="artifacts/generation_refusals.json"; refs=load(b,ref_entry); refs["entries"]=[{"cohort_key":{"id":"ZZ99-D99","run":1},"fail_bytes_sha256":"1"*64,"byte_count":4,"rejection_record":"model declared FAIL — test refusal"}]
    save(b,ref_entry,refs); data=(b/ref_entry).read_bytes(); plan["candidate_generation"]["refusals"]["sha256"]=sha(data); plan["candidate_generation"]["refusals"]["byte_count"]=len(data)
    save(b,"plan.json",plan); refresh_plan_binding(b)
    r,c=run(b); assert c==1 and "keys absent from frozen plan cohorts" in problems(r)


def test_fabricated_generation_refused_statistic_fail_closed(tmp_path):
    b=clone(tmp_path); rp="report.training.json"; report=load(b,rp); report["aggregation"]["generation_refused"]=["PY03-D05/run1"]; save(b,rp,report); repin(b)
    r,c=run(b); assert c==1 and "does not exactly account cohort refused keys" in problems(r)


def test_refusals_unknown_schema_key_fail_closed(tmp_path):
    b=clone(tmp_path); rp="report.training.json"; report=load(b,rp); report["aggregation"]["invented_refusal_category"]=[]; save(b,rp,report); repin(b)
    r,c=run(b); assert c==1 and "report.aggregation: shape mismatch" in problems(r)


def test_refusal_aware_all_rows_refused_positive(tmp_path):
    b=clone(tmp_path); make_all_rows_refused(b)
    r,c=run(b); assert c==0 and r["outcome"]=="verified", problems(r)


def test_refusal_aware_reports_absent_when_all_rows_refused_required(tmp_path):
    b=clone(tmp_path); make_all_rows_refused(b)
    # Reintroduce one stale report role: an all-refused cohort must not be measured.
    shutil.copy(SRC/"report.training.json",b/"report.training.json")
    pin=load(b,"PINNED_SOURCE.json"); pin["files"].append({"path":"report.training.json","role":"report","sha256":sha((b/"report.training.json").read_bytes())}); save(b,"PINNED_SOURCE.json",pin)
    r,c=run(b); assert c==1 and "measured rows overlap generation-refused keys" in problems(r)


def mutate_refusals_artifact(b,mutate):
    plan=load(b,"plan.json"); path="artifacts/generation_refusals.json"; obj=load(b,path); mutate(obj); save(b,path,obj)
    data=(b/path).read_bytes(); plan["candidate_generation"]["refusals"]["sha256"]=sha(data); plan["candidate_generation"]["refusals"]["byte_count"]=len(data)
    save(b,"plan.json",plan); refresh_plan_binding(b)


def test_refusals_rejection_record_prefix_fail_closed(tmp_path):
    b=clone(tmp_path)
    def mutate(obj): obj["entries"]=[{"cohort_key":{"id":"PY03-D05","run":1},"fail_bytes_sha256":"1"*64,"byte_count":4,"rejection_record":"parse failure — not a model refusal"}]
    mutate_refusals_artifact(b,mutate)
    plan=load(b,"plan.json"); plan["candidate_generation"]["refused_rows"]=["PY03-D05/run1"]; save(b,"plan.json",plan); refresh_plan_binding(b)
    r,c=run(b); assert c==1 and "verbatim model-refusal rejection record" in problems(r)


def test_refusals_duplicate_entry_fail_closed(tmp_path):
    b=clone(tmp_path)
    entry={"cohort_key":{"id":"PY03-D05","run":1},"fail_bytes_sha256":"1"*64,"byte_count":4,"rejection_record":"model declared FAIL — test refusal"}
    def mutate(obj): obj["entries"]=[dict(entry),dict(entry)]
    mutate_refusals_artifact(b,mutate)
    plan=load(b,"plan.json"); plan["candidate_generation"]["refused_rows"]=["PY03-D05/run1"]; save(b,"plan.json",plan); refresh_plan_binding(b)
    r,c=run(b); assert c==1 and "duplicate key PY03-D05/run1" in problems(r)


def test_refusals_entries_plan_accounting_mismatch_fail_closed(tmp_path):
    b=clone(tmp_path)
    def mutate(obj): obj["entries"]=[]
    mutate_refusals_artifact(b,mutate)
    plan=load(b,"plan.json"); plan["candidate_generation"]["refused_rows"]=["PY03-D05/run1"]; save(b,"plan.json",plan); refresh_plan_binding(b)
    r,c=run(b); assert c==1 and "coverage mismatch against plan refused_rows" in problems(r)
