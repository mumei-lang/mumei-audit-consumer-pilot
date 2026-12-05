import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import recheck_iteration2_v2_evidence as base
import replay_iteration2_measurement_stage01 as stage01

ROOT = Path(__file__).resolve().parents[1]
ROUND3 = ROOT / "evidence" / "iteration2-real-bundles" / "round3"


def copy_round3(tmp_path):
    target = tmp_path / "bundle"
    shutil.copytree(ROUND3, target)
    return target


def edit_json(path, mutate):
    doc = json.loads(path.read_text())
    mutate(doc)
    path.write_text(json.dumps(doc, ensure_ascii=False, sort_keys=True))


def first_row_path(bundle):
    return bundle / "report.training.json"


def mutate_first_report_row(bundle, mutate_row):
    path = first_row_path(bundle)

    def edit(doc):
        mutate_row(doc["rows"][0])

    edit_json(path, edit)


def test_round3_stage1_reapplies_twenty_six_rows():
    result, code = stage01.replay_stage1(ROUND3)
    assert code == 0 and result["outcome"] == "verified", result["problems"]
    assert result["rows_reapplied"] == 26
    assert result["rows_matched"] == 26
    assert result["rows_mismatched"] == 0
    assert len(result["row_results"]) == 26


def test_round3_stage1_output_redacts_classification_values():
    result, _code = stage01.replay_stage1(ROUND3)
    assert result["classification_values_redacted"] is True
    assert all(set(row) == {"cohort", "id", "run", "classification_match"} for row in result["row_results"])
    assert "false_acceptance_resolution" not in json.dumps(result["row_results"])


def test_round3_stage0_without_sidecar_bytes_fails_closed_but_bundle_inventory_is_verified():
    result, code = stage01.validate_stage0(ROUND3)
    assert code == 1
    assert result["outcome"] == "not_established"
    assert result["bundle_closure"]["outcome"] == "verified", result["bundle_closure"]["problems"]
    assert stage01.MISSING_SIDECAR in result["sidecar_closure"]["problems"]
    assert result["inventory"]["measured_rows"] == 26
    assert result["inventory"]["vacuity_artifacts"] == 26
    assert result["inventory"]["retention_artifacts"] == 26
    assert result["inventory"]["row_evidence_artifacts"] == 26


def test_persisted_round3_stage0_and_stage1_results_are_verified_and_redacted():
    overlay = ROUND3 / "consumer_verification"
    stage0 = json.loads((overlay / "measurement-replay-stage0-result.json").read_text())
    stage1 = json.loads((overlay / "measurement-replay-stage1-result.json").read_text())
    assert stage0["outcome"] == "verified" and stage0["problems"] == []
    assert stage0["sidecar_inventory"]["byte_closure"] == "checked"
    assert stage0["sidecar_inventory"]["port_rows"] == 26
    assert stage0["sidecar_inventory"]["witness_replay_inputs"] == 12
    assert stage1["outcome"] == "verified" and stage1["problems"] == []
    assert stage1["rows_reapplied"] == 26 and stage1["rows_mismatched"] == 0
    assert stage1["classification_values_redacted"] is True


def test_classification_mutation_fails(tmp_path):
    bundle = copy_round3(tmp_path)

    def mutate(row):
        row["classification"] = "not_established" if row["classification"] != "not_established" else "regression"

    mutate_first_report_row(bundle, mutate)
    result, code = stage01.replay_stage1(bundle)
    assert code == 1 and result["outcome"] == "not_established"
    assert result["rows_mismatched"] == 1


def test_transcript_outcome_mutation_is_not_laundered_into_report(tmp_path):
    bundle = copy_round3(tmp_path)

    def mutate(doc):
        doc["fixed_verify_raw"]["outcome"] = "inconclusive"

    edit_json(bundle / "iteration2" / "row-evidence" / "PY05-D01" / "run1", mutate)
    result, code = stage01.replay_stage1(bundle)
    assert code == 1
    assert any("post-replacement outcomes diverge" in p for p in result["problems"])


def test_operational_failure_transcript_is_extracted_independently(tmp_path):
    bundle = copy_round3(tmp_path)

    def mutate(doc):
        doc["buggy_verify_raw"]["outcome"] = "inconclusive"
        doc["buggy_verify_raw"]["status"] = "timeout"
        doc["buggy_verify_raw"]["failure_kind"] = "budget_exhausted"

    edit_json(bundle / "iteration2" / "row-evidence" / "PY05-D01" / "run1", mutate)
    result, code = stage01.replay_stage1(bundle)
    assert code == 1
    assert any("operational_failure diverges" in p for p in result["problems"])


def test_vacuity_artifact_verdict_mutation_fails(tmp_path):
    bundle = copy_round3(tmp_path)

    def mutate(doc):
        doc["verdict"] = "unknown"

    edit_json(bundle / "iteration2" / "vacuity" / "PY05-D01" / "run1", mutate)
    result, code = stage01.replay_stage1(bundle)
    assert code == 1
    assert any("vacuity verdict diverges" in p or "vacuity: evidence artifact digest mismatch" in p for p in result["problems"])


def test_retention_artifact_verdict_mutation_fails(tmp_path):
    bundle = copy_round3(tmp_path)

    def mutate(doc):
        doc["verdict"] = "excluded" if doc["verdict"] == "retained" else "retained"

    edit_json(bundle / "iteration2" / "retention" / "PY05-D01" / "run1", mutate)
    result, code = stage01.replay_stage1(bundle)
    assert code == 1
    assert any("retention verdict diverges" in p or "retention: evidence artifact digest mismatch" in p for p in result["problems"])


def test_baseline_label_mutation_fails_against_frozen_plan(tmp_path):
    bundle = copy_round3(tmp_path)

    def mutate(row):
        row["baseline_label_reference"]["is_false_acceptance"] = not row["baseline_label_reference"]["is_false_acceptance"]

    mutate_first_report_row(bundle, mutate)
    result, code = stage01.replay_stage1(bundle)
    assert code == 1
    assert any("baseline label is_false_acceptance diverges" in p for p in result["problems"])


def test_aggregation_rows_mutation_fails(tmp_path):
    bundle = copy_round3(tmp_path)

    def mutate(doc):
        doc["aggregation"]["rows_measured"] += 1

    edit_json(bundle / "report.training.json", mutate)
    result, code = stage01.replay_stage1(bundle)
    assert code == 1
    assert any("aggregation.rows_measured mismatch" in p for p in result["problems"])


def test_generation_refused_aggregation_mutation_fails(tmp_path):
    bundle = copy_round3(tmp_path)

    def mutate(doc):
        doc["aggregation"]["generation_refused"] = ["invented/run1"]

    edit_json(bundle / "report.training.json", mutate)
    result, code = stage01.replay_stage1(bundle)
    assert code == 1
    assert any("aggregation.generation_refused mismatch" in p for p in result["problems"])


def test_missing_row_evidence_fails(tmp_path):
    bundle = copy_round3(tmp_path)
    (bundle / "iteration2" / "row-evidence" / "PY05-D01" / "run1").unlink()
    result, code = stage01.replay_stage1(bundle)
    assert code == 1
    assert any("row_evidence" in p and ("referenced bytes absent" in p or "artifact digest mismatch" in p) for p in result["problems"])


def test_duplicate_measured_row_fails(tmp_path):
    bundle = copy_round3(tmp_path)

    def mutate(doc):
        doc["rows"].append(dict(doc["rows"][0]))

    edit_json(bundle / "report.training.json", mutate)
    result, code = stage01.replay_stage1(bundle)
    assert code == 1
    assert any("duplicate measured row" in p or "measured row coverage mismatch" in p for p in result["problems"])


def test_decision_table_missing_catchall_fails(tmp_path):
    bundle = copy_round3(tmp_path)

    def mutate(doc):
        doc["classification"]["decision_table"] = [row for row in doc["classification"]["decision_table"] if row["role"] != "catchall"]

    edit_json(bundle / "plan.json", mutate)
    result, code = stage01.replay_stage1(bundle)
    assert code == 1
    assert any("catchall" in p for p in result["problems"])


def test_decision_table_oracle_inversion_fails(tmp_path):
    bundle = copy_round3(tmp_path)

    def mutate(doc):
        for row in doc["classification"]["decision_table"]:
            if row["classification"] == "false_acceptance_resolution":
                row["classification"] = "not_resolved"
                break

    edit_json(bundle / "plan.json", mutate)
    result, code = stage01.replay_stage1(bundle)
    assert code == 1
    assert any("oracle mismatch" in p or "embedded plan digest" in p for p in result["problems"])


def test_missing_intermediate_reference_fails(tmp_path):
    bundle = copy_round3(tmp_path)

    def mutate(row):
        row["evidence_artifacts"] = row["evidence_artifacts"][1:]

    mutate_first_report_row(bundle, mutate)
    result, code = stage01.replay_stage1(bundle)
    assert code == 1
    assert any("missing vacuity artifact reference" in p for p in result["problems"])


def test_stage0_bundle_intermediate_loss_fails_closed(tmp_path):
    bundle = copy_round3(tmp_path)
    (bundle / "iteration2" / "retention" / "PY05-D01" / "run1").unlink()
    result, code = stage01.validate_stage0(bundle)
    assert code == 1
    assert result["bundle_closure"]["outcome"] == "not_established"
    assert any("retention" in p for p in result["bundle_closure"]["problems"])


def test_sidecar_manifest_shape_rejects_unknown_top_level_key():
    manifest = json.loads((ROUND3 / "consumer_verification" / "replay-sidecar-v2-manifest.json").read_text())
    manifest["unexpected"] = True
    problems = []
    stage01.validate_sidecar_manifest_shape(manifest, problems)
    assert any("exact keys violation" in p for p in problems)


def test_file_pin_positive_and_negative(tmp_path):
    path = tmp_path / "bytes.bin"
    path.write_bytes(b"abc")
    digest = base.sha256_bytes(b"abc")
    problems = []
    stage01.validate_file_pin(tmp_path, {"file": "bytes.bin", "sha256": digest, "byte_count": 3}, "pin", problems)
    assert problems == []
    problems = []
    stage01.validate_file_pin(tmp_path, {"file": "bytes.bin", "sha256": digest, "byte_count": 4}, "pin", problems)
    assert "pin: byte count mismatch" in problems
    problems = []
    stage01.validate_file_pin(tmp_path, {"file": "../bytes.bin", "sha256": digest, "byte_count": 3}, "pin", problems)
    assert any("unsafe relative path" in p or "path escapes" in p for p in problems)


def test_stage01_test_registered_in_consumer_semantics_workflow():
    workflow = (ROOT / ".github" / "workflows" / "consumer-semantics.yml").read_text()
    assert "tests/test_iteration2_measurement_replay_stage01.py" in workflow
    assert "scripts/replay_iteration2_measurement_stage01.py" in workflow


def test_malformed_sidecar_contract_types_fail_closed_without_traceback(tmp_path):
    manifest = json.loads((ROUND3 / "consumer_verification" / "replay-sidecar-v2-manifest.json").read_text())
    manifest["invocation_contract"] = []
    manifest["output_stability_classification"] = []
    problems = []
    stage01.validate_sidecar_bytes(tmp_path, manifest, [], None, ROUND3, problems)
    assert "sidecar invocation contract: object required" in problems
    assert "sidecar output stability classification must remain producer_declared_deterministic" in problems


def test_pre_refusal_round1_profile_is_verified_and_explicit():
    result, code = stage01.replay_stage1(ROOT / "evidence" / "iteration2-real-bundles" / "round1")
    assert code == 0 and result["outcome"] == "verified"
    assert result["rows_reapplied"] == 26 and result["rows_matched"] == 26
    assert result["compatibility_profile"]["name"] == "iteration2-pre-refusal/v0"
    assert result["compatibility_profile"]["generation_refused_accounting"] == "absent_by_frozen_schema"


def test_round2_and_round3_use_refusal_aware_profile():
    for round_name, rows in (("round2", 20), ("round3", 26)):
        result, code = stage01.replay_stage1(ROOT / "evidence" / "iteration2-real-bundles" / round_name)
        assert code == 0 and result["outcome"] == "verified"
        assert result["rows_reapplied"] == rows and result["rows_matched"] == rows
        assert result["compatibility_profile"]["name"] == "iteration2-refusal-aware/v1"


def test_pre_refusal_profile_rejects_retrofitted_aggregation_key(tmp_path):
    bundle = tmp_path / "round1"
    shutil.copytree(ROOT / "evidence" / "iteration2-real-bundles" / "round1", bundle)

    def mutate(doc):
        doc["aggregation"]["generation_refused"] = []

    edit_json(bundle / "report.training.json", mutate)
    result, code = stage01.replay_stage1(bundle)
    assert code == 1
    assert any("must be absent under the pinned pre-refusal profile" in p for p in result["problems"])


def test_refusal_aware_profile_still_rejects_missing_generation_refused(tmp_path):
    bundle = copy_round3(tmp_path)

    def mutate(doc):
        doc["aggregation"].pop("generation_refused", None)

    edit_json(bundle / "report.training.json", mutate)
    result, code = stage01.replay_stage1(bundle)
    assert code == 1
    assert any("aggregation.generation_refused mismatch" in p for p in result["problems"])


def test_persisted_round1_round2_stage1_results_use_expected_profiles():
    r1 = json.loads((ROOT / "evidence" / "iteration2-real-bundles" / "round1" / "consumer_verification" / "measurement-replay-stage1-result.json").read_text())
    r2 = json.loads((ROOT / "evidence" / "iteration2-real-bundles" / "round2" / "consumer_verification" / "measurement-replay-stage1-result.json").read_text())
    assert r1["outcome"] == "verified" and r1["compatibility_profile"]["name"] == "iteration2-pre-refusal/v0"
    assert r2["outcome"] == "verified" and r2["compatibility_profile"]["name"] == "iteration2-refusal-aware/v1"
