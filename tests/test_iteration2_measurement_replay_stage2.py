import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import replay_iteration2_measurement_stage2 as stage2

ROOT = Path(__file__).resolve().parents[1]
ROUND3 = ROOT / "evidence" / "iteration2-real-bundles" / "round3"
SIDECAR = ROOT / "tests" / "fixtures" / "iteration2-stage2-sidecar"


def copy_tree(src, tmp_path, name):
    dst = tmp_path / name
    shutil.copytree(src, dst)
    return dst


def edit_json(path, mutate):
    doc = json.loads(path.read_text())
    mutate(doc)
    path.write_text(json.dumps(doc, ensure_ascii=False, sort_keys=True))


def run(bundle, sidecar):
    return stage2.replay_stage2(bundle, sidecar)


def test_round3_stage2_components_and_missing_vacuity_closure():
    result, code = run(ROUND3, SIDECAR)
    assert code == 1
    assert result["outcome"] == "not_established"
    assert result["problems"] == []
    assert result["rows_processed"] == 26
    assert result["component_outcomes"] == {
        "baseline_witness_retention_recomputation": "verified",
        "row_field_transcription": "verified",
        "substitution_and_rendered_digest_recomputation": "verified",
        "vacuity_control_witness_replay": "missing_evidence",
    }
    assert result["vacuity_rows_missing_control_witness_closure"] == 26
    assert result["counts_redacted_by_component"] == {
        "retention_mismatch_rows": 0,
        "substitution_mismatch_rows": 0,
        "transcription_mismatch_rows": 0,
    }


def test_persisted_stage2_result_is_honest_not_established():
    result = json.loads((ROUND3 / "consumer_verification" / "measurement-replay-stage2-result.json").read_text())
    assert result["schema"] == stage2.SCHEMA
    assert result["outcome"] == "not_established"
    assert result["problems"] == []
    assert result["component_outcomes"]["vacuity_control_witness_replay"] == "missing_evidence"
    assert "correctness" in result["boundary"]


def test_retention_witness_value_mutation_fails(tmp_path):
    bundle = copy_tree(ROUND3, tmp_path, "bundle")
    sidecar = copy_tree(SIDECAR, tmp_path, "sidecar")
    edit_json(sidecar / "witnesses" / "replay_PY05-D01.json", lambda doc: doc["inputs"][0]["values"].update(x=99999))
    result, code = run(bundle, sidecar)
    assert code == 1
    assert any("baseline witness sidecar pin mismatch" in p for p in result["problems"])


def test_port_byte_mutation_fails_source_and_rendered_replay(tmp_path):
    bundle = copy_tree(ROUND3, tmp_path, "bundle")
    sidecar = copy_tree(SIDECAR, tmp_path, "sidecar")
    path = sidecar / "ports" / "PY05-D01" / "fixed.mm"
    path.write_text(path.read_text() + "\n")
    result, code = run(bundle, sidecar)
    assert code == 1
    assert result["counts_redacted_by_component"]["substitution_mismatch_rows"] > 0
    assert any("rendered fixed digest mismatch" in p or "source fixed port digest mismatch" in p for p in result["problems"])


def test_candidate_requires_mutation_fails_digest_control_and_retention(tmp_path):
    bundle = copy_tree(ROUND3, tmp_path, "bundle")
    edit_json(bundle / "candidates" / "PY05-D01" / "run1.json", lambda doc: doc.update(requires="false"))
    result, code = run(bundle, SIDECAR)
    assert code == 1
    assert any("candidate artifact digest transcription mismatch" in p for p in result["problems"])
    assert result["counts_redacted_by_component"]["transcription_mismatch_rows"] > 0


def test_evidence_artifact_order_mutation_fails(tmp_path):
    bundle = copy_tree(ROUND3, tmp_path, "bundle")

    def mutate(doc):
        row = doc["rows"][0]
        row["evidence_artifacts"] = list(reversed(row["evidence_artifacts"]))

    edit_json(bundle / "report.training.json", mutate)
    result, code = run(bundle, SIDECAR)
    assert code == 1
    assert any("ordered reference/digest list mismatch" in p for p in result["problems"])


def test_report_retention_verdict_mutation_fails(tmp_path):
    bundle = copy_tree(ROUND3, tmp_path, "bundle")

    def mutate(doc):
        row = doc["rows"][0]
        row["baseline_witness_retention"]["verdict"] = "excluded" if row["baseline_witness_retention"]["verdict"] == "retained" else "retained"

    edit_json(bundle / "report.training.json", mutate)
    result, code = run(bundle, SIDECAR)
    assert code == 1
    assert any("report retention row-field transcription mismatch" in p for p in result["problems"])


def test_vacuity_control_digest_mutation_fails(tmp_path):
    bundle = copy_tree(ROUND3, tmp_path, "bundle")
    edit_json(bundle / "iteration2" / "vacuity" / "PY05-D01" / "run1", lambda doc: doc.update(control_spec_sha256="0" * 64))
    result, code = run(bundle, SIDECAR)
    assert code == 1
    assert result["counts_redacted_by_component"]["transcription_mismatch_rows"] > 0


def test_missing_witness_file_fails_closed(tmp_path):
    sidecar = copy_tree(SIDECAR, tmp_path, "sidecar")
    (sidecar / "witnesses" / "replay_PY05-D01.json").unlink()
    result, code = run(ROUND3, sidecar)
    assert code == 1
    assert any("baseline witness" in p for p in result["problems"])


def test_bounded_expression_semantics():
    verdict, _ = stage2.retention_verdict("x / 0 == 0", ["x"], {"x": "i64"}, {"x": -3})
    assert verdict == "unknown"
    verdict, _ = stage2.retention_verdict("x >= 0 && x <= 10", ["x"], {"x": "i64"}, {"x": 3})
    assert verdict == "retained"
    verdict, _ = stage2.retention_verdict("x >= 0", ["x"], {"x": "i64"}, {"x": -1})
    assert verdict == "excluded"
    verdict, _ = stage2.retention_verdict("flag == true", ["flag"], {"flag": "bool"}, {"flag": True})
    assert verdict == "retained"


def test_bounded_expression_rejects_unsupported_or_malformed_inputs():
    assert stage2.retention_verdict("x > 0 => x >= 0", ["x"], {"x": "i64"}, {"x": 1})[0] == "unknown"
    assert stage2.retention_verdict("x >= 0", ["x"], {"x": "i64"}, {"x": True})[0] == "unknown"
    assert stage2.retention_verdict("x >= 0", ["x"], {"x": "i64"}, {"x": 2**63})[0] == "unknown"
    assert stage2.retention_verdict("x >= 0", ["x"], {"x": "i64"}, {})[0] == "unknown"


def test_substitution_preserves_non_clause_bytes():
    port = "atom f(x: i64) -> i64\n  requires: old;\n  ensures: old;\n  body: {\n    x\n  }\n"
    rendered = stage2.substitute_contract(port, "f", "new_req", "new_ens")
    assert rendered is not None
    assert "requires: new_req;" in rendered and "ensures: new_ens;" in rendered
    assert stage2.substitution_invariant(port, rendered)
    assert not stage2.substitution_invariant(port, rendered + " ")
    assert stage2.substitute_contract(port, "other", "a", "b") is None


def test_control_spec_digest_is_deterministic_candidate_derivation():
    candidate = json.loads((ROUND3 / "candidates" / "PY05-D01" / "run1.json").read_text())
    vacuity = json.loads((ROUND3 / "iteration2" / "vacuity" / "PY05-D01" / "run1").read_text())
    import recheck_iteration2_v2_evidence as base
    assert base.sha256_bytes(stage2.build_control_spec(candidate).encode()) == vacuity["control_spec_sha256"]
    assert "ensures: false;" in stage2.build_control_spec(candidate)


def test_stage2_test_registered_in_consumer_semantics_workflow():
    workflow = (ROOT / ".github" / "workflows" / "consumer-semantics.yml").read_text()
    assert "tests/test_iteration2_measurement_replay_stage2.py" in workflow
    assert "scripts/replay_iteration2_measurement_stage2.py" in workflow
