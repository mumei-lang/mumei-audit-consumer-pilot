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
            if ref.startswith("synthetic://vacuity/"):
                row["vacuity_control_evidence"]["artifact_digest"] = artifact["sha256"]
            if ref.startswith("synthetic://retention/"):
                row["baseline_witness_retention"]["artifact_digest"] = artifact["sha256"]
    save(bundle, "report.confirmatory.json", report)
    repin(bundle)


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
    assert code == 1 and "synthetic non-promotion boundary mismatch" in problems(report)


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
    assert code == 1 and "manifest digest mismatch" in problems(report)


def test_candidate_byte_count_tamper_fails(tmp_path):
    bundle = clone(tmp_path)
    plan = load(bundle, "plan.json")
    plan["candidate_generation"]["candidate_bytes"]["byte_count"] += 1
    save(bundle, "plan.json", plan)
    repin(bundle)
    report, code = run(bundle)
    assert code == 1 and "byte_count mismatch" in problems(report)


def test_iteration1_row_mapping_reference_missing_fails(tmp_path):
    bundle = clone(tmp_path)
    rel = "artifacts/baseline_iteration1.json"
    artifact = load(bundle, rel)
    artifact["rows"] = [r for r in artifact["rows"] if r["artifact_row_reference"] != "artifact-row-PY04-D10-run1"]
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
    b=clone(tmp_path); p=load(b,'plan.json'); comp=p['cohorts']['confirmatory']['baseline_composition']; comp['correct_behavior_rows']=1; comp['correct_behavior_distinct_defects']=0; save(b,'plan.json',p); repin(b)
    r,c=run(b); assert c==1 and 'structurally unmeasurable' in problems(r)
