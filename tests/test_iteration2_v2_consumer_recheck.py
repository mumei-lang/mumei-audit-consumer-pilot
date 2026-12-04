import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import recheck_iteration2_v2_evidence as rv

SRC = Path(__file__).resolve().parents[1] / "evidence" / "iteration2-v2-synthetic"
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "recheck_iteration2_v2_evidence.py"


def clone(tmp_path):
    dst = tmp_path / "bundle"
    shutil.copytree(SRC, dst)
    return dst


def load(bundle, rel):
    return json.loads((bundle / rel).read_text())


def save(bundle, rel, obj):
    (bundle / rel).write_text(json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n")


def repin(bundle):
    pin = load(bundle, "PINNED_SOURCE.json")
    for entry in pin["files"]:
        entry["sha256"] = hashlib.sha256((bundle / entry["path"]).read_bytes()).hexdigest()
    save(bundle, "PINNED_SOURCE.json", pin)


def refresh_report_artifact_digests(bundle):
    pin = load(bundle, "PINNED_SOURCE.json")
    by_ref = {e["reference"]: e for e in pin["files"] if e["role"] == "artifact"}
    report = load(bundle, "report.confirmatory.json")
    for row in report["rows"]:
        digests = {}
        for artifact in row["evidence_artifacts"]:
            entry = by_ref[artifact["reference"]]
            digest = hashlib.sha256((bundle / entry["path"]).read_bytes()).hexdigest()
            artifact["sha256"] = digest
            digests[digest] = artifact["reference"]
        # witness rows bind through the same digest-bearing evidence edges
        for artifact in row["evidence_artifacts"]:
            ref = artifact["reference"]
            if "/vacuity/" in ref:
                row["vacuity_control_evidence"]["artifact_digest"] = artifact["sha256"]
            if "/retention/" in ref:
                row["baseline_witness_retention"]["artifact_digest"] = artifact["sha256"]
    save(bundle, "report.confirmatory.json", report)
    repin(bundle)


def refresh_plan_and_report_binding(bundle):
    plan = load(bundle, "plan.json")
    digest = rv.plan_digest(plan)
    plan["plan_digest"] = digest
    save(bundle, "plan.json", plan)
    vac_rel = "artifacts/vacuity_PY04-D10_run1.json"
    vacuity = load(bundle, vac_rel)
    vacuity["plan_digest"] = digest
    save(bundle, vac_rel, vacuity)
    report = load(bundle, "report.confirmatory.json")
    report["evaluation_plan_digest"] = digest
    save(bundle, "report.confirmatory.json", report)


def make_real_shaped(bundle):
    """Transform the committed synthetic fixture into a test-generated real-shaped bundle.
    This is not represented as real evidence; it only proves the machinery does not
    structurally require synthetic markers."""
    def realref(reference):
        return reference.replace("synthetic://", "artifact://", 1) if isinstance(reference, str) else reference

    pin = load(bundle, "PINNED_SOURCE.json")
    pin["synthetic_fixture"] = False
    pin["boundary"] = rv.REAL_SHAPED_BUNDLE_BOUNDARY
    for entry in pin["files"]:
        if entry["role"] == "artifact":
            entry["reference"] = realref(entry["reference"])

    # Remove synthetic markers from every JSON artifact and replace textual notes;
    # schema-exact artifacts (candidate manifest, iteration-1 report) carry no marker.
    for artifact_path in sorted((bundle / "artifacts").glob("*.json")):
        rel = str(artifact_path.relative_to(bundle))
        obj = load(bundle, rel)
        obj.pop("synthetic", None)
        if rel.endswith("baseline_iteration1.json"):
            obj["boundary"] = "test-generated real-shaped iteration-1 artifact fixture — schema-shape test data only"
        elif rel.endswith("vacuity_PY04-D10_run1.json"):
            obj["reason"] = "test-generated real-shaped witness replay fixture"
        elif rel.endswith("retention_PY04-D10_run1.json"):
            obj["reason"] = "test-generated real-shaped retention fixture"
        elif rel.endswith("row_evidence_PY04-D10_run1.json"):
            obj["note"] = "test-generated real-shaped row evidence fixture only"
        elif rel.startswith("artifacts/candidate_") and not rel.endswith("candidate_manifest.json"):
            obj["note"] = "test-generated real-shaped structural fixture only"
        save(bundle, rel, obj)

    # Candidate artifact bytes changed, so recompute manifest entries and references.
    manifest_rel = "artifacts/candidate_manifest.json"
    manifest = load(bundle, manifest_rel)
    for entry in manifest["entries"]:
        entry["artifact_reference"] = realref(entry["artifact_reference"])
        pin_entry = next(e for e in pin["files"] if e.get("reference") == entry["artifact_reference"])
        data = (bundle / pin_entry["path"]).read_bytes()
        entry["sha256"] = hashlib.sha256(data).hexdigest()
        entry["byte_count"] = len(data)
    save(bundle, manifest_rel, manifest)

    # Real-shaped dry runs must pin a policy document and executor identity.
    policy_rel = "artifacts/policy_document.json"
    save(bundle, policy_rel, {
        "schema": "test-generated-policy-document/v0",
        "policy_id": "test-generated-real-shaped-policy",
        "note": "test-generated real-shaped structural fixture only",
    })
    policy_bytes = (bundle / policy_rel).read_bytes()
    policy_sha = hashlib.sha256(policy_bytes).hexdigest()
    pin["files"].append({"path": policy_rel, "reference": "artifact://policy-document", "role": "artifact", "sha256": policy_sha})

    plan = load(bundle, "plan.json")
    generation = plan["candidate_generation"]
    generation["candidate_bytes"]["manifest_reference"] = realref(generation["candidate_bytes"]["manifest_reference"])
    manifest_bytes = (bundle / manifest_rel).read_bytes()
    generation["candidate_bytes"]["manifest_digest"] = hashlib.sha256(manifest_bytes).hexdigest()
    generation["candidate_bytes"]["byte_count"] = len(manifest_bytes)
    generation["provenance"] = {"class": "producer_declared", "trust_basis": rv.PRODUCER_DECLARED_TRUST_BASIS}
    generation["policy_document"] = {"reference": "artifact://policy-document", "sha256": policy_sha}
    plan["measurement_executor"] = {
        "mode": "pinned_binary",
        "source_commit": "0" * 40,
        "binary_sha256": "1" * 64,
        "version": "test-generated-real-shaped-v0",
    }
    for cohort in plan["cohorts"].values():
        binding = cohort["baseline_labels_binding"]
        binding["artifact_reference"] = realref(binding["artifact_reference"])
        binding["sha256"] = hashlib.sha256((bundle / "artifacts" / "baseline_iteration1.json").read_bytes()).hexdigest()
    save(bundle, "plan.json", plan)

    report = load(bundle, "report.confirmatory.json")
    report["synthetic"] = False
    entries = {f"{e['cohort_key']['id']}/run{e['cohort_key']['run']}": e for e in manifest["entries"]}
    for row in report["rows"]:
        key = f"{row['cohort_key']['id']}/run{row['cohort_key']['run']}"
        entry = entries[key]
        row["candidate_artifact"] = {"reference": entry["artifact_reference"], "sha256": entry["sha256"]}
        for artifact in row["evidence_artifacts"]:
            artifact["reference"] = realref(artifact["reference"])
    save(bundle, "report.confirmatory.json", report)

    save(bundle, "PINNED_SOURCE.json", pin)
    refresh_plan_and_report_binding(bundle)
    refresh_report_artifact_digests(bundle)


def run(bundle):
    return rv.recheck(bundle)


def problems(report):
    return " | ".join(report["problems"])


def test_positive_bundle_verified():
    report, code = run(SRC)
    assert code == 0
    assert report["outcome"] == "verified"
    assert len(report["checks"]) == 7
    assert report["problems"] == []


def test_decision_table_distinguishes_refuted_from_not_proven():
    plan = load(SRC, "plan.json")
    table = plan["classification"]["decision_table"]
    base = {
        "solver_operational_failure": False,
        "vacuity_control_failure": False,
        "baseline_false_acceptance": True,
        "baseline_correct_behavior": False,
        "post_buggy": True,
    }
    assert rv.classify_with_table(table, {**base, "post_fixed": True}) == "false_acceptance_resolution"
    assert rv.classify_with_table(table, {**base, "post_fixed": False}) == "over_strengthening_indicator"
    assert rv.classify_with_table(table, {**base, "post_buggy": False, "post_fixed": True}) == "not_resolved"


def test_correct_retained_requires_buggy_refuted_and_fixed_proven():
    plan = load(SRC, "plan.json")
    table = plan["classification"]["decision_table"]
    base = {
        "solver_operational_failure": False,
        "vacuity_control_failure": False,
        "baseline_false_acceptance": False,
        "baseline_correct_behavior": True,
    }
    assert rv.classify_with_table(table, {**base, "post_buggy": True, "post_fixed": True}) == "correct_behavior_retained"
    assert rv.classify_with_table(table, {**base, "post_buggy": True, "post_fixed": False}) == "regression"
    assert rv.classify_with_table(table, {**base, "post_buggy": False, "post_fixed": True}) == "regression"


def test_bundle_pin_unknown_key_rejected(tmp_path):
    bundle = clone(tmp_path)
    pin = load(bundle, "PINNED_SOURCE.json")
    pin["unexpected"] = True
    save(bundle, "PINNED_SOURCE.json", pin)
    report, code = run(bundle)
    assert code == 1 and "bundle: shape mismatch" in problems(report)


def test_bundle_boundary_overclaim_rejected(tmp_path):
    bundle = clone(tmp_path)
    pin = load(bundle, "PINNED_SOURCE.json")
    pin["boundary"] += " and correctness evidence"
    save(bundle, "PINNED_SOURCE.json", pin)
    report, code = run(bundle)
    assert code == 1 and "non-promotion boundary mismatch" in problems(report)


def test_cli_nonzero_for_tampered_bundle(tmp_path):
    bundle = clone(tmp_path)
    artifact = bundle / "artifacts" / "vacuity_PY04-D10_run1.json"
    artifact.write_bytes(artifact.read_bytes() + b" ")
    proc = subprocess.run([sys.executable, str(SCRIPT), str(bundle)], capture_output=True, text=True, check=False)
    assert proc.returncode != 0
    assert '"outcome": "not_established"' in proc.stdout


def test_pin_artifact_digest_mismatch_fails(tmp_path):
    bundle = clone(tmp_path)
    artifact = bundle / "artifacts" / "vacuity_PY04-D10_run1.json"
    artifact.write_bytes(artifact.read_bytes() + b" ")
    report, code = run(bundle)
    assert code == 1 and "sha256 mismatch" in problems(report)


def test_missing_vacuity_artifact_bytes_fails(tmp_path):
    bundle = clone(tmp_path)
    (bundle / "artifacts" / "vacuity_PY04-D10_run1.json").unlink()
    report, code = run(bundle)
    assert code == 1 and "bytes missing" in problems(report)


def test_missing_baseline_iteration1_bytes_fails(tmp_path):
    bundle = clone(tmp_path)
    (bundle / "artifacts" / "baseline_iteration1.json").unlink()
    report, code = run(bundle)
    assert code == 1 and ("bytes missing" in problems(report) or "iteration-1 artifact bytes absent" in problems(report))


def test_malformed_vacuity_artifact_json_fails(tmp_path):
    bundle = clone(tmp_path)
    (bundle / "artifacts" / "vacuity_PY04-D10_run1.json").write_text("{not json")
    refresh_report_artifact_digests(bundle)
    report, code = run(bundle)
    assert code == 1 and "strict JSON parse failed" in problems(report)


def test_vacuity_verdict_mismatch_fails(tmp_path):
    bundle = clone(tmp_path)
    rel = "artifacts/vacuity_PY04-D10_run1.json"
    artifact = load(bundle, rel)
    artifact["verdict"] = "witness_inconsistent"
    save(bundle, rel, artifact)
    refresh_report_artifact_digests(bundle)
    report, code = run(bundle)
    assert code == 1 and "vacuity artifact: artifact verdict does not match row claimed verdict" in problems(report)


def test_retention_verdict_mismatch_fails(tmp_path):
    bundle = clone(tmp_path)
    rel = "artifacts/retention_PY04-D10_run1.json"
    artifact = load(bundle, rel)
    artifact["verdict"] = "excluded"
    save(bundle, rel, artifact)
    refresh_report_artifact_digests(bundle)
    report, code = run(bundle)
    assert code == 1 and "retention artifact: artifact verdict does not match row claimed verdict" in problems(report)


def test_vacuity_retention_vocabulary_cross_injection_fails(tmp_path):
    bundle = clone(tmp_path)
    report_obj = load(bundle, "report.confirmatory.json")
    report_obj["rows"][0]["vacuity_control_evidence"]["verdict"] = "retained"
    save(bundle, "report.confirmatory.json", report_obj)
    rel = "artifacts/vacuity_PY04-D10_run1.json"
    artifact = load(bundle, rel)
    artifact["verdict"] = "retained"
    save(bundle, rel, artifact)
    refresh_report_artifact_digests(bundle)
    report, code = run(bundle)
    assert code == 1 and "retention vocabulary injected into vacuity evidence" in problems(report)


def test_retention_vacuity_vocabulary_cross_injection_fails(tmp_path):
    bundle = clone(tmp_path)
    report_obj = load(bundle, "report.confirmatory.json")
    report_obj["rows"][0]["baseline_witness_retention"]["verdict"] = "nonempty_witness_replayed"
    save(bundle, "report.confirmatory.json", report_obj)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "vacuity vocabulary injected into retention evidence" in problems(report)


def test_baseline_boolean_tamper_fails(tmp_path):
    bundle = clone(tmp_path)
    report_obj = load(bundle, "report.confirmatory.json")
    report_obj["rows"][0]["baseline_label_reference"]["is_correct_behavior"] = False
    save(bundle, "report.confirmatory.json", report_obj)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "baseline is_correct_behavior does not verbatim-match frozen plan label" in problems(report)


def test_artifact_row_reference_mismatch_fails(tmp_path):
    bundle = clone(tmp_path)
    report_obj = load(bundle, "report.confirmatory.json")
    report_obj["rows"][0]["baseline_label_reference"]["artifact_row_reference"] = "artifact-row-other"
    save(bundle, "report.confirmatory.json", report_obj)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "artifact_row_reference does not match frozen row_mapping" in problems(report)


def test_cohort_coverage_mismatch_fails(tmp_path):
    bundle = clone(tmp_path)
    report_obj = load(bundle, "report.confirmatory.json")
    report_obj["rows"][0]["cohort_key"] = {"id": "PY04-D10", "run": 2}
    save(bundle, "report.confirmatory.json", report_obj)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "cohort coverage mismatch" in problems(report)


def test_wrong_classification_fails(tmp_path):
    bundle = clone(tmp_path)
    report_obj = load(bundle, "report.confirmatory.json")
    report_obj["rows"][0]["classification"] = "regression"
    save(bundle, "report.confirmatory.json", report_obj)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "does not match re-applied frozen table" in problems(report)


def test_operational_failure_forces_not_established_fails(tmp_path):
    bundle = clone(tmp_path)
    report_obj = load(bundle, "report.confirmatory.json")
    report_obj["rows"][0]["operational_failure"] = "solver timeout"
    save(bundle, "report.confirmatory.json", report_obj)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "does not match re-applied frozen table" in problems(report)


def test_float_in_report_rejected(tmp_path):
    bundle = clone(tmp_path)
    report_obj = load(bundle, "report.confirmatory.json")
    report_obj["aggregation"]["rows_measured"] = 1.5
    save(bundle, "report.confirmatory.json", report_obj)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "floats are prohibited" in problems(report)


def test_duplicate_key_in_plan_rejected(tmp_path):
    bundle = clone(tmp_path)
    path = bundle / "plan.json"
    text = path.read_text()
    path.write_text(text.replace("{", '{"schema_version":"duplicate","schema_version":"duplicate",', 1))
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "duplicate JSON object key" in problems(report)


def test_real_looking_synthetic_provenance_fails(tmp_path):
    bundle = clone(tmp_path)
    plan = load(bundle, "plan.json")
    plan["candidate_generation"]["provenance"]["class"] = "mumei_counterexample_on_buggy"
    save(bundle, "plan.json", plan)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "never real-looking provenance" in problems(report)


def test_report_synthetic_false_fails(tmp_path):
    bundle = clone(tmp_path)
    report_obj = load(bundle, "report.confirmatory.json")
    report_obj["synthetic"] = False
    save(bundle, "report.confirmatory.json", report_obj)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "cannot claim real measurement evidence" in problems(report)


def test_undeclared_provenance_cannot_be_retained(tmp_path):
    bundle = clone(tmp_path)
    report_obj = load(bundle, "report.confirmatory.json")
    report_obj["rows"][0]["baseline_witness_retention"]["witness_provenance_classification"] = "undeclared"
    save(bundle, "report.confirmatory.json", report_obj)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "undeclared provenance never yields retained/excluded" in problems(report)


def test_merged_outcome_field_rejected(tmp_path):
    bundle = clone(tmp_path)
    report_obj = load(bundle, "report.confirmatory.json")
    report_obj["rows"][0]["post_replacement_outcome"] = "merged"
    save(bundle, "report.confirmatory.json", report_obj)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "merged outcome fields are prohibited" in problems(report)


def test_bare_outcome_field_rejected(tmp_path):
    bundle = clone(tmp_path)
    report_obj = load(bundle, "report.confirmatory.json")
    report_obj["rows"][0]["buggy_outcome"] = "proven"
    save(bundle, "report.confirmatory.json", report_obj)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "bare outcome field" in problems(report)


def test_decision_table_oracle_violation_fails(tmp_path):
    bundle = clone(tmp_path)
    plan = load(bundle, "plan.json")
    del plan["classification"]["decision_table"][5]["conditions"]["post_fixed"]
    save(bundle, "plan.json", plan)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and ("oracle mismatch" in problems(report) or "no rule covers state" in problems(report))


def test_denominator_recalculation_fails(tmp_path):
    bundle = clone(tmp_path)
    plan = load(bundle, "plan.json")
    plan["cohorts"]["confirmatory"]["denominators"]["rows"] = 2
    save(bundle, "plan.json", plan)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "denominators.rows" in problems(report)


def test_candidate_bytes_digest_tamper_fails(tmp_path):
    bundle = clone(tmp_path)
    plan = load(bundle, "plan.json")
    plan["candidate_generation"]["candidate_bytes"]["manifest_digest"] = "0" * 64
    save(bundle, "plan.json", plan)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "manifest raw sha256 mismatch" in problems(report)


def test_candidate_byte_count_tamper_fails(tmp_path):
    bundle = clone(tmp_path)
    plan = load(bundle, "plan.json")
    plan["candidate_generation"]["candidate_bytes"]["byte_count"] += 1
    save(bundle, "plan.json", plan)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "byte_count mismatch" in problems(report)


def test_candidate_manifest_raw_sha256_mismatch_rejected(tmp_path):
    b=clone(tmp_path); rel=b/'artifacts'/'candidate_manifest.json'; rel.write_bytes(rel.read_bytes()+b' '); repin(b)
    r,c=run(b); assert c==1 and 'manifest raw sha256 mismatch' in problems(r)


def test_candidate_manifest_byte_count_mismatch_rejected(tmp_path):
    b=clone(tmp_path); p=load(b,'plan.json'); p['candidate_generation']['candidate_bytes']['byte_count']+=1; save(b,'plan.json',p); repin(b)
    r,c=run(b); assert c==1 and 'manifest byte_count mismatch' in problems(r)


def test_candidate_manifest_missing_cohort_key_rejected(tmp_path):
    b=clone(tmp_path); rel='artifacts/candidate_manifest.json'; m=load(b,rel); m['entries']=m['entries'][1:]; save(b,rel,m); repin(b)
    r,c=run(b); assert c==1 and 'cohort key coverage mismatch' in problems(r) and 'missing=' in problems(r)


def test_candidate_manifest_extra_cohort_key_rejected(tmp_path):
    b=clone(tmp_path); rel='artifacts/candidate_manifest.json'; m=load(b,rel); extra=dict(m['entries'][0]); extra['cohort_key']={'id':'ZZ99-D99','run':1}; m['entries'].append(extra); save(b,rel,m); repin(b)
    r,c=run(b); assert c==1 and 'cohort key coverage mismatch' in problems(r) and 'extra=' in problems(r)


def test_candidate_manifest_duplicate_cohort_key_rejected(tmp_path):
    b=clone(tmp_path); rel='artifacts/candidate_manifest.json'; m=load(b,rel); m['entries'].append(dict(m['entries'][0])); save(b,rel,m); repin(b)
    r,c=run(b); assert c==1 and 'duplicate key' in problems(r)


def test_candidate_artifact_sha256_mismatch_rejected(tmp_path):
    b=clone(tmp_path); rel=b/'artifacts'/'candidate_PY04-D10_run1.json'; rel.write_bytes(rel.read_bytes()+b' '); repin(b)
    r,c=run(b); assert c==1 and 'candidate artifact sha256 mismatch' in problems(r)


def test_candidate_artifact_byte_count_mismatch_rejected(tmp_path):
    b=clone(tmp_path); rel='artifacts/candidate_manifest.json'; m=load(b,rel)
    entry=next(e for e in m['entries'] if e['cohort_key']['id']=='PY04-D10'); entry['byte_count']+=1; save(b,rel,m); repin(b)
    r,c=run(b); assert c==1 and 'candidate artifact byte_count mismatch' in problems(r)


def test_candidate_manifest_bytes_missing_rejected(tmp_path):
    b=clone(tmp_path); (b/'artifacts'/'candidate_manifest.json').unlink()
    r,c=run(b); assert c==1 and 'referenced manifest bytes absent' in problems(r)


def test_candidate_artifact_bytes_missing_rejected(tmp_path):
    b=clone(tmp_path); (b/'artifacts'/'candidate_PY04-D10_run1.json').unlink()
    r,c=run(b); assert c==1 and 'candidate artifact bytes absent' in problems(r)


def test_report_row_candidate_artifact_mismatch_rejected(tmp_path):
    b=clone(tmp_path); report_obj=load(b,'report.confirmatory.json'); report_obj['rows'][0]['candidate_artifact']['sha256']='0'*64; save(b,'report.confirmatory.json',report_obj); repin(b)
    r,c=run(b); assert c==1 and 'does not exactly match manifest entry' in problems(r)


def test_report_row_candidate_artifact_reference_mismatch_rejected(tmp_path):
    b=clone(tmp_path); report_obj=load(b,'report.confirmatory.json'); report_obj['rows'][0]['candidate_artifact']['reference']='synthetic://candidate/PY03-D05-run1'; save(b,'report.confirmatory.json',report_obj); repin(b)
    r,c=run(b); assert c==1 and 'does not exactly match manifest entry' in problems(r)


def test_real_shaped_policy_document_malformed_shape_rejected(tmp_path):
    b=clone(tmp_path); make_real_shaped(b); p=load(b,'plan.json'); p['candidate_generation']['policy_document']={'reference':'artifact://policy-document'}; save(b,'plan.json',p); repin(b)
    r,c=run(b); assert c==1 and 'candidate_generation.policy_document: shape mismatch' in problems(r)


def test_real_shaped_policy_document_missing_rejected(tmp_path):
    b=clone(tmp_path); make_real_shaped(b); (b/'artifacts'/'policy_document.json').unlink()
    r,c=run(b); assert c==1 and 'policy_document: referenced bytes absent' in problems(r)


def test_real_shaped_policy_document_digest_mismatch_rejected(tmp_path):
    b=clone(tmp_path); make_real_shaped(b); rel=b/'artifacts'/'policy_document.json'; rel.write_bytes(rel.read_bytes()+b' '); repin(b)
    r,c=run(b); assert c==1 and 'policy_document: sha256 mismatch' in problems(r)


def test_real_shaped_synthetic_executor_mixture_rejected(tmp_path):
    b=clone(tmp_path); make_real_shaped(b); p=load(b,'plan.json'); p['measurement_executor']={'mode':'synthetic_no_measurement'}; save(b,'plan.json',p); repin(b)
    r,c=run(b); assert c==1 and 'producer_declared candidates require pinned_binary executor' in problems(r)


def test_synthetic_pinned_executor_mixture_rejected(tmp_path):
    b=clone(tmp_path); p=load(b,'plan.json'); p['measurement_executor']={'mode':'pinned_binary','source_commit':'0'*40,'binary_sha256':'1'*64,'version':'v0'}; save(b,'plan.json',p); repin(b)
    r,c=run(b); assert c==1 and 'synthetic candidates require synthetic_no_measurement executor' in problems(r)


def test_real_shaped_vacuity_plan_digest_absent_rejected(tmp_path):
    b=clone(tmp_path); make_real_shaped(b); rel='artifacts/vacuity_PY04-D10_run1.json'; v=load(b,rel); v.pop('plan_digest'); save(b,rel,v); refresh_report_artifact_digests(b)
    r,c=run(b); assert c==1 and 'real-shaped protocol requires plan_digest' in problems(r)


def test_real_shaped_vacuity_plan_digest_mismatch_rejected(tmp_path):
    b=clone(tmp_path); make_real_shaped(b); rel='artifacts/vacuity_PY04-D10_run1.json'; v=load(b,rel); v['plan_digest']='0'*64; save(b,rel,v); refresh_report_artifact_digests(b)
    r,c=run(b); assert c==1 and 'declared plan_digest does not bind the frozen plan' in problems(r)


def test_candidate_manifest_schema_mismatch_rejected(tmp_path):
    b=clone(tmp_path); rel='artifacts/candidate_manifest.json'; m=load(b,rel); m['schema_version']='mumei-demo.invented-candidate-manifest/v999'; save(b,rel,m); repin(b)
    r,c=run(b); assert c==1 and 'must exactly equal iteration2 candidate manifest schema' in problems(r)


def test_candidate_manifest_entry_exact_keys_rejected(tmp_path):
    b=clone(tmp_path); rel='artifacts/candidate_manifest.json'; m=load(b,rel); m['entries'][0]['unexpected']=1; save(b,rel,m); repin(b)
    r,c=run(b); assert c==1 and 'candidate_manifest.entries[0]: shape mismatch' in problems(r)


def test_measurement_executor_missing_rejected(tmp_path):
    b=clone(tmp_path); p=load(b,'plan.json'); p.pop('measurement_executor'); save(b,'plan.json',p); repin(b)
    r,c=run(b); assert c==1 and 'measurement_executor' in problems(r)


def test_pinned_executor_source_commit_malformed_rejected(tmp_path):
    b=clone(tmp_path); make_real_shaped(b); p=load(b,'plan.json'); p['measurement_executor']['source_commit']='abc'; save(b,'plan.json',p); repin(b)
    r,c=run(b); assert c==1 and 'source_commit: must be exact 40-char lowercase hex commit' in problems(r)


def test_synthetic_nonnull_policy_document_rejected(tmp_path):
    b=clone(tmp_path); p=load(b,'plan.json'); p['candidate_generation']['policy_document']={'reference':'synthetic://policy','sha256':'0'*64}; save(b,'plan.json',p); repin(b)
    r,c=run(b); assert c==1 and 'synthetic dry-run must carry null policy_document' in problems(r)


def test_synthetic_marker_exemption_cannot_be_reused_by_other_artifacts(tmp_path):
    b=clone(tmp_path); rel='artifacts/row_evidence_PY04-D10_run1.json'; artifact=load(b,rel); artifact.pop('synthetic'); artifact['schema_version']=rv.CANDIDATE_MANIFEST_SCHEMA; save(b,rel,artifact); refresh_report_artifact_digests(b)
    r,c=run(b); assert c==1 and 'JSON artifact lacks explicit synthetic=true marker' in problems(r)


def test_invalidation_required_rule_missing_rejected(tmp_path):
    b=clone(tmp_path); p=load(b,'plan.json'); p['post_outcome_invalidation']['rules']=p['post_outcome_invalidation']['rules'][1:]; save(b,'plan.json',p); repin(b)
    r,c=run(b); assert c==1 and 'missing required verbatim rule' in problems(r)


def test_invalidation_malformed_shape_rejected(tmp_path):
    b=clone(tmp_path); p=load(b,'plan.json'); p['post_outcome_invalidation']=['not-an-object']; save(b,'plan.json',p); repin(b)
    r,c=run(b); assert c==1 and 'exact object shape {rules} required' in problems(r)


def test_invalidation_extra_key_rejected(tmp_path):
    b=clone(tmp_path); p=load(b,'plan.json'); p['post_outcome_invalidation']['partial_salvage_allowed']=True; save(b,'plan.json',p); repin(b)
    r,c=run(b); assert c==1 and 'exact object shape {rules} required' in problems(r)


def test_invalidation_duplicate_rule_rejected(tmp_path):
    b=clone(tmp_path); p=load(b,'plan.json'); rules=p['post_outcome_invalidation']['rules']; rules.append(rules[0]); save(b,'plan.json',p); repin(b)
    r,c=run(b); assert c==1 and 'duplicate rules prohibited' in problems(r)


def test_iteration1_row_mapping_reference_missing_fails(tmp_path):
    bundle = clone(tmp_path)
    rel = "artifacts/baseline_iteration1.json"
    artifact = load(bundle, rel)
    artifact["rows"] = [r for r in artifact["rows"] if not (r["id"] == "PY04-D10" and r["run"] == 1)]
    save(bundle, rel, artifact)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "row_mapping reference absent" in problems(report)


def test_retention_wrong_artifact_schema_fails(tmp_path):
    bundle = clone(tmp_path)
    rel = "artifacts/retention_PY04-D10_run1.json"
    artifact = load(bundle, rel)
    artifact["schema"] = rv.REPLAY_WITNESS_SCHEMA
    save(bundle, rel, artifact)
    refresh_report_artifact_digests(bundle)
    report, code = run(bundle)
    assert code == 1 and "retention artifact: schema mismatch" in problems(report)


def test_vacuity_boundary_tamper_fails(tmp_path):
    bundle = clone(tmp_path)
    report_obj = load(bundle, "report.confirmatory.json")
    report_obj["rows"][0]["vacuity_control_evidence"]["boundary"] = "resolution evidence"
    save(bundle, "report.confirmatory.json", report_obj)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "boundary: must match replay witness boundary verbatim" in problems(report)

def test_candidate_provenance_witness_class_rejected(tmp_path):
    b=clone(tmp_path); p=load(b,'plan.json'); p['candidate_generation']['provenance']['class']='hand_picked'; save(b,'plan.json',p); repin(b)
    r,c=run(b); assert c==1 and 'outside candidate provenance classes' in problems(r)

def test_baseline_composition_tamper_rejected(tmp_path):
    b=clone(tmp_path); p=load(b,'plan.json'); p['cohorts']['confirmatory']['baseline_composition']['correct_behavior_rows']=0; save(b,'plan.json',p); repin(b)
    r,c=run(b); assert c==1 and 'baseline_composition.correct_behavior_rows' in problems(r)

def test_zero_correct_composition_makes_retained_unmeasurable(tmp_path):
    b=clone(tmp_path); p=load(b,'plan.json'); cohort=p['cohorts']['confirmatory']
    label=cohort['baseline_labels']['PY04-D10/run1']; label['is_correct_behavior']=False
    cohort['baseline_composition'].update(correct_behavior_rows=0, correct_behavior_distinct_defects=0, unclassified_rows=1)
    save(b,'plan.json',p); repin(b)
    r,c=run(b); assert c==1 and 'structurally unmeasurable' in problems(r)


def test_real_shaped_bundle_positive(tmp_path):
    bundle = clone(tmp_path)
    make_real_shaped(bundle)
    report, code = run(bundle)
    assert code == 0, problems(report)
    assert report["outcome"] == "verified"


def test_real_shaped_pin_with_synthetic_internals_rejected(tmp_path):
    bundle = clone(tmp_path)
    pin = load(bundle, "PINNED_SOURCE.json")
    pin["synthetic_fixture"] = False
    pin["boundary"] = rv.REAL_SHAPED_BUNDLE_BOUNDARY
    save(bundle, "PINNED_SOURCE.json", pin)
    report, code = run(bundle)
    detail = problems(report)
    assert code == 1
    assert "real-shaped bundle requires explicit synthetic=false" in detail
    assert "real-shaped bundle requires producer_declared candidate provenance" in detail
    assert "real-shaped bundle cannot use synthetic:// references" in detail
    assert "real-shaped JSON artifact must not contain a synthetic marker field" in detail


def test_real_shaped_residual_synthetic_marker_rejected(tmp_path):
    bundle = clone(tmp_path)
    make_real_shaped(bundle)
    rel = "artifacts/row_evidence_PY04-D10_run1.json"
    artifact = load(bundle, rel)
    artifact["synthetic"] = True
    save(bundle, rel, artifact)
    refresh_report_artifact_digests(bundle)
    report, code = run(bundle)
    assert code == 1 and "real-shaped JSON artifact must not contain a synthetic marker field" in problems(report)


def test_real_shaped_false_synthetic_marker_rejected(tmp_path):
    bundle = clone(tmp_path)
    make_real_shaped(bundle)
    rel = "artifacts/row_evidence_PY04-D10_run1.json"
    artifact = load(bundle, rel)
    artifact["synthetic"] = False
    save(bundle, rel, artifact)
    refresh_report_artifact_digests(bundle)
    report, code = run(bundle)
    assert code == 1 and "real-shaped JSON artifact must not contain a synthetic marker field" in problems(report)


def test_real_shaped_report_synthetic_true_mixture_rejected(tmp_path):
    bundle = clone(tmp_path)
    make_real_shaped(bundle)
    report_obj = load(bundle, "report.confirmatory.json")
    report_obj["synthetic"] = True
    save(bundle, "report.confirmatory.json", report_obj)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "real-shaped bundle requires explicit synthetic=false" in problems(report)


def test_real_shaped_producer_declared_missing_trust_basis_rejected(tmp_path):
    bundle = clone(tmp_path)
    make_real_shaped(bundle)
    plan = load(bundle, "plan.json")
    plan["candidate_generation"]["provenance"] = {"class": "producer_declared"}
    save(bundle, "plan.json", plan)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "real-shaped bundle requires exact declaration-only trust basis" in problems(report)


def test_real_iteration1_flat_rows_positive(tmp_path):
    bundle = clone(tmp_path)
    artifact = load(bundle, "artifacts/baseline_iteration1.json")
    assert artifact["schema"] == rv.ITERATION1_SCHEMA
    row = next(r for r in artifact["rows"] if r["id"] == "PY04-D10" and r["run"] == 1)
    assert row["baseline_is_correct_behavior"] is True
    report, code = run(bundle)
    assert code == 0 and report["outcome"] == "verified"


def test_invented_nested_iteration1_shape_rejected(tmp_path):
    bundle = clone(tmp_path)
    rel = "artifacts/baseline_iteration1.json"
    artifact = load(bundle, rel)
    row = next(r for r in artifact["rows"] if r["id"] == "PY04-D10" and r["run"] == 1)
    row["baseline_label"] = {
        "buggy_outcome": row["baseline_buggy_outcome_verbatim"],
        "fixed_outcome": row["baseline_fixed_outcome_verbatim"],
        "is_false_acceptance": row["baseline_is_false_acceptance"],
        "is_correct_behavior": row["baseline_is_correct_behavior"],
    }
    row["artifact_row_reference"] = "artifact-row-invented"
    save(bundle, rel, artifact)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "invented nested baseline_label/artifact_row_reference shape" in problems(report)


def test_iteration1_binding_schema_skip_prevented(tmp_path):
    bundle = clone(tmp_path)
    plan = load(bundle, "plan.json")
    for cohort in plan["cohorts"].values():
        cohort["baseline_labels_binding"]["artifact_schema"] = "mumei-demo.invented-iteration1/v999"
    save(bundle, "plan.json", plan)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "artifact_schema must exactly equal" in problems(report)


def test_retention_defect_id_mismatch_rejected(tmp_path):
    bundle = clone(tmp_path)
    rel = "artifacts/retention_PY04-D10_run1.json"
    artifact = load(bundle, rel)
    artifact["defect_id"] = "PY03-D05"
    save(bundle, rel, artifact)
    refresh_report_artifact_digests(bundle)
    report, code = run(bundle)
    assert code == 1 and "defect_id does not match report row cohort defect id" in problems(report)


def test_schema_valid_bytes_absent_vacuity_is_not_verified(tmp_path):
    bundle = clone(tmp_path)
    report_obj = load(bundle, "report.confirmatory.json")
    row = report_obj["rows"][0]
    row["vacuity_control_evidence"]["verdict"] = "unknown"
    row["vacuity_control_evidence"]["artifact_digest"] = None
    row["classification"] = "not_established"
    save(bundle, "report.confirmatory.json", report_obj)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "schema-valid bytes-absent vacuity verdict" in problems(report)
    assert "consumer strict byte verification treats this as not verified" in problems(report)

def test_iteration1_row_mapping_wrong_key_position_rejected(tmp_path):
    b=clone(tmp_path); p=load(b,'plan.json')
    p['cohorts']['confirmatory']['baseline_labels_binding']['row_mapping']['PY04-D10/run1']='rows[id=PY03-D05,run=1]'
    save(b,'plan.json',p); repin(b)
    r,c=run(b); assert c==1 and 'different artifact row than the cohort key' in problems(r)

def test_iteration1_duplicate_rows_rejected(tmp_path):
    b=clone(tmp_path); rel='artifacts/baseline_iteration1.json'; artifact=load(b,rel)
    artifact['rows'].append(dict(artifact['rows'][0])); save(b,rel,artifact); repin(b)
    r,c=run(b); assert c==1 and 'duplicate id/run rows' in problems(r)

def test_not_established_rules_non_string_rejected(tmp_path):
    b=clone(tmp_path); p=load(b,'plan.json'); p['classification']['not_established_rules']=['valid',1]
    save(b,'plan.json',p); repin(b)
    r,c=run(b); assert c==1 and 'non-empty string array' in problems(r)

def test_merged_prohibited_non_string_rejected(tmp_path):
    b=clone(tmp_path); p=load(b,'plan.json'); p['classification']['merged_outcome_fields_prohibited']=['outcome','merged_outcome','post_replacement_outcome',1]
    save(b,'plan.json',p); repin(b)
    r,c=run(b); assert c==1 and 'merged_outcome_fields_prohibited' in problems(r)

def test_producer_declared_missing_trust_basis_rejected(tmp_path):
    b=clone(tmp_path); p=load(b,'plan.json'); p['candidate_generation']['provenance']={'class':'producer_declared'}
    save(b,'plan.json',p); repin(b)
    r,c=run(b); assert c==1 and 'trust_basis' in problems(r)

def test_candidate_provenance_class_in_witness_position_rejected(tmp_path):
    b=clone(tmp_path); report_obj=load(b,'report.confirmatory.json')
    report_obj['rows'][0]['baseline_witness_retention']['witness_provenance_classification']='producer_declared'
    save(b,'report.confirmatory.json',report_obj); repin(b)
    r,c=run(b); assert c==1 and 'outside pinned classes' in problems(r)

def test_malformed_row_evidence_json_in_synthetic_bundle_rejected(tmp_path):
    b=clone(tmp_path); (b/'artifacts'/'row_evidence_PY04-D10_run1.json').write_text('{not json')
    refresh_report_artifact_digests(b)
    r,c=run(b); assert c==1 and 'strict JSON parse failed' in problems(r)

def test_not_established_result_does_not_claim_consumer_verified(tmp_path):
    b=clone(tmp_path); artifact=b/'artifacts'/'vacuity_PY04-D10_run1.json'; artifact.write_bytes(artifact.read_bytes()+b' ')
    r,c=run(b); assert c==1 and r['outcome']=='not_established' and r['consumer_verified']==[] and r['consumer_verification_scope']
