import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import replay_iteration2_measurement_stage3 as stage3

ROOT = Path(__file__).resolve().parents[1]
ROUND3 = ROOT / "evidence" / "iteration2-real-bundles" / "round3"
ROUND1 = ROOT / "evidence" / "iteration2-real-bundles" / "round1"


def copy_round3(tmp_path):
    dst = tmp_path / "bundle"
    shutil.copytree(ROUND3, dst)
    return dst


def edit_json(path, mutate):
    doc = json.loads(path.read_text())
    mutate(doc)
    path.write_text(json.dumps(doc, ensure_ascii=False, sort_keys=True))


def test_round3_stage3_reconstructs_reports_and_manifest_verified():
    result, code = stage3.replay_stage3(ROUND3)
    assert code == 0 and result["outcome"] == "verified"
    assert result["rows_reconstructed"] == 26
    assert result["reports_reconstructed"] == 4
    assert result["report_byte_exact_matches"] == 4
    assert result["report_semantic_mismatches"] == 0
    assert result["manifest_access_log_entries_reconstructed"] == 107
    assert result["manifest_access_log_exact_match"] is True
    assert result["manifest_deterministic_fields_exact_match"] is True


def test_persisted_stage3_result_is_verified_and_bounded():
    result = json.loads((ROUND3 / "consumer_verification" / "measurement-replay-stage3-result.json").read_text())
    assert result["schema"] == stage3.SCHEMA
    assert result["outcome"] == "verified" and result["problems"] == []
    assert "producer-declared metadata" in result["actor_timestamp_policy"]
    assert "correctness" in result["boundary"]


def test_round1_stage3_uses_prerefusal_profile_and_verifies():
    result, code = stage3.replay_stage3(ROUND1)
    assert code == 0 and result["outcome"] == "verified"
    assert result["compatibility_profile"]["name"] == "iteration2-pre-refusal/v0"
    assert result["rows_reconstructed"] == 26
    assert result["report_byte_exact_matches"] == 4
    assert result["problems"] == []


def test_refusal_aware_round3_profile_is_preserved():
    result, code = stage3.replay_stage3(ROUND3)
    assert code == 0
    assert result["compatibility_profile"]["name"] == "iteration2-refusal-aware/v1"


def test_classification_mutation_breaks_row_reconstruction(tmp_path):
    bundle = copy_round3(tmp_path)
    edit_json(bundle / "report.training.json", lambda doc: doc["rows"][0].update(classification="not_established"))
    result, code = stage3.replay_stage3(bundle)
    assert code == 1
    assert any("semantic reconstruction mismatch" in p for p in result["problems"])


def test_transcript_mutation_breaks_row_reconstruction(tmp_path):
    bundle = copy_round3(tmp_path)
    edit_json(bundle / "iteration2" / "row-evidence" / "PY05-D01" / "run1", lambda doc: doc["fixed_verify_raw"].update(outcome="inconclusive"))
    result, code = stage3.replay_stage3(bundle)
    assert code == 1
    assert result["outcome"] == "not_established"


def test_vacuity_verdict_mutation_breaks_digest_chain(tmp_path):
    bundle = copy_round3(tmp_path)
    edit_json(bundle / "iteration2" / "vacuity" / "PY05-D01" / "run1", lambda doc: doc.update(verdict="unknown"))
    result, code = stage3.replay_stage3(bundle)
    assert code == 1
    assert any("semantic reconstruction mismatch" in p for p in result["problems"])


def test_candidate_byte_mutation_breaks_digest_chain(tmp_path):
    bundle = copy_round3(tmp_path)
    edit_json(bundle / "candidates" / "PY05-D01" / "run1.json", lambda doc: doc.update(requires="false"))
    result, code = stage3.replay_stage3(bundle)
    assert code == 1
    assert result["outcome"] == "not_established"


def test_report_row_order_mutation_fails(tmp_path):
    bundle = copy_round3(tmp_path)
    edit_json(bundle / "report.training.json", lambda doc: doc.update(rows=list(reversed(doc["rows"]))))
    result, code = stage3.replay_stage3(bundle)
    assert code == 1
    assert any("report.training.json" in p for p in result["problems"])


def test_report_byte_formatting_mutation_is_detected(tmp_path):
    bundle = copy_round3(tmp_path)
    path = bundle / "report.training.json"
    doc = json.loads(path.read_text())
    path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n")
    result, code = stage3.replay_stage3(bundle)
    assert code == 1
    assert any("byte serialization mismatch only" in p for p in result["problems"])
    assert result["report_semantic_mismatches"] == 0


def test_manifest_access_log_mutation_fails(tmp_path):
    bundle = copy_round3(tmp_path)
    edit_json(bundle / "measurement_manifest.json", lambda doc: doc["artifact_access_log"].pop())
    result, code = stage3.replay_stage3(bundle)
    assert code == 1
    assert result["manifest_access_log_exact_match"] is False
    assert result["manifest_deterministic_fields_exact_match"] is False


def test_manifest_cohort_order_mutation_fails(tmp_path):
    bundle = copy_round3(tmp_path)
    edit_json(bundle / "measurement_manifest.json", lambda doc: doc.update(cohorts_measured=list(reversed(doc["cohorts_measured"]))))
    result, code = stage3.replay_stage3(bundle)
    assert code == 1
    assert result["manifest_deterministic_fields_exact_match"] is False


def test_missing_row_evidence_fails_closed(tmp_path):
    bundle = copy_round3(tmp_path)
    (bundle / "iteration2" / "row-evidence" / "PY05-D01" / "run1").unlink()
    result, code = stage3.replay_stage3(bundle)
    assert code == 1
    assert any("referenced bytes absent" in p for p in result["problems"])


def test_plan_digest_mutation_fails_closed(tmp_path):
    bundle = copy_round3(tmp_path)
    edit_json(bundle / "plan.json", lambda doc: doc.update(plan_digest="0" * 64))
    result, code = stage3.replay_stage3(bundle)
    assert code == 1
    assert any("embedded plan digest" in p for p in result["problems"])


def test_stage3_test_registered_in_consumer_semantics_workflow():
    workflow = (ROOT / ".github" / "workflows" / "consumer-semantics.yml").read_text()
    assert "tests/test_iteration2_measurement_replay_stage3.py" in workflow
    assert "scripts/replay_iteration2_measurement_stage3.py" in workflow
