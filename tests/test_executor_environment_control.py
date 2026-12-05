import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import run_iteration2_executor_environment_control as c


def test_substitute_replaces_requires_and_ensures():
 x='atom f(x: i64) -> i64\n  requires: x >= 0;\n  ensures: result >= 0;\n  body: x\n'
 y=c.substitute(x,'f','x > 0','result > 0');assert 'requires: x > 0;' in y and 'ensures: result > 0;' in y and 'body: x' in y
def test_substitute_missing_atom_returns_none():
 assert c.substitute('atom g(x: i64) -> i64\n requires: true;\n ensures: true;\n body: x\n','f','x','y') is None
def test_boundary_is_explicit():
 assert 'never correctness' in c.BOUNDARY and 'semantic-equivalence' in c.BOUNDARY

def make_input_tree(tmp_path, mutate=None):
    import hashlib
    import json

    bundle = tmp_path / "bundle"
    producer = tmp_path / "producer"
    port = producer / "port"
    port.mkdir(parents=True)
    (bundle / "candidates" / "D").mkdir(parents=True)
    (bundle / "iteration2" / "row-evidence" / "D").mkdir(parents=True)
    source = "atom f(x: i64) -> i64\n  requires: x >= 0;\n  ensures: result >= 0;\n  body: x\n"
    for variant in ("buggy", "fixed"):
        (port / f"{variant}.mm").write_text(source)
    candidate = {"atom": "f", "requires": "x > 0", "ensures": "result > 0"}
    cb = json.dumps(candidate).encode()
    (bundle / "candidates" / "D" / "run1.json").write_bytes(cb)
    evidence = {"rendered_buggy_sha256": "0" * 64, "rendered_fixed_sha256": "0" * 64}
    (bundle / "iteration2" / "row-evidence" / "D" / "run1").write_text(json.dumps(evidence))
    row = {"cohort_key": {"id": "D", "run": 1}, "candidate_artifact": {"sha256": hashlib.sha256(cb).hexdigest()}}
    man = {"ports": {"D/run1": {"port_path_in_producer_repo": "port", "buggy_mm_sha256": hashlib.sha256(source.encode()).hexdigest(), "fixed_mm_sha256": hashlib.sha256(source.encode()).hexdigest()}}}
    if mutate == "candidate-digest":
        row["candidate_artifact"]["sha256"] = "0" * 64
    if mutate == "port-digest":
        man["ports"]["D/run1"]["buggy_mm_sha256"] = "0" * 64
    return row, man, bundle, producer


def call_one_row(tmp_path, mutate=None):
    row, man, bundle, producer = make_input_tree(tmp_path, mutate)
    return c.one_row((row, man, bundle, producer, tmp_path / "unused-executor", tmp_path / "pinned", tmp_path / "altered"))[1]


def test_candidate_digest_mismatch_fails_closed(tmp_path):
    assert call_one_row(tmp_path, "candidate-digest")["error"] == "candidate digest mismatch"


def test_port_digest_mismatch_fails_closed_before_execution(tmp_path):
    result = call_one_row(tmp_path, "port-digest")
    assert "pinned port bytes absent/digest mismatch" in result["problems"][0]


def test_rendered_digest_mismatch_fails_closed_before_execution(tmp_path):
    result = call_one_row(tmp_path)
    assert result["pinned_complete"] is False
    assert result["altered_exact_match"] is False
    assert any("rendered input digest mismatch" in x for x in result["problems"])


def test_round4_environment_control_evidence_is_digest_consistent():
    import gzip
    import hashlib
    import json

    root = Path(__file__).resolve().parents[1] / "evidence" / "iteration2-real-bundles" / "round4" / "consumer_verification" / "environment-negative-control"
    manifest = json.loads((root / "environment-control-evidence-manifest.json").read_text())
    compressed = (root / manifest["altered_z3"]["compressed_file"]).read_bytes()
    assert hashlib.sha256(compressed).hexdigest() == manifest["altered_z3"]["compressed_sha256"]
    raw = gzip.decompress(compressed)
    assert hashlib.sha256(raw).hexdigest() == manifest["altered_z3"]["raw_sha256"]
    validation = json.loads((root / "negative-control-validation.stdout.json").read_text())
    assert validation["outcome"] == "verified" and validation["divergence_observed"] is True
    summary = json.loads((root / "environment-control-summary.json").read_text())
    assert summary["pinned_result"]["verified"] == 34
    assert len(summary["divergent_rows"]) == 29
    assert (root / manifest["altered_z3"]["license_notice_file"]).is_file()


def test_executor_digest_preflight_fails_closed(tmp_path):
    import json

    import pytest
    binary = tmp_path / "executor"
    binary.write_bytes(b"wrong")
    pin = tmp_path / "pin"
    pin.mkdir()
    (pin / "libz3.so.4").write_bytes(b"z")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"executor": {"sha256": "0" * 64, "byte_count": 1}}))
    with pytest.raises(ValueError, match="executor bytes"):
        c.run(tmp_path, manifest, tmp_path, binary, pin, tmp_path, tmp_path / "out")


def test_pinned_z3_digest_preflight_fails_closed(tmp_path):
    import hashlib
    import json

    import pytest
    binary = tmp_path / "executor"
    payload = b"executor"
    binary.write_bytes(payload)
    pin = tmp_path / "pin"
    pin.mkdir()
    (pin / "libz3.so.4").write_bytes(b"wrong-z3")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"executor": {"sha256": hashlib.sha256(payload).hexdigest(), "byte_count": len(payload)}, "z3_runtime": {"files": {"libz3.so.4": {"sha256": "0" * 64, "bytes": 1}}}}))
    with pytest.raises(ValueError, match="pinned z3 bytes"):
        c.run(tmp_path, manifest, tmp_path, binary, pin, tmp_path, tmp_path / "out")


def test_round4_soname_trap_control_evidence_is_consistent():
    import json

    root = Path(__file__).resolve().parents[1] / "evidence" / "iteration2-real-bundles" / "round4" / "consumer_verification" / "environment-soname-trap-control"
    manifest = json.loads((root / "soname-trap-evidence-manifest.json").read_text())
    summary = json.loads((root / "environment-control-summary.json").read_text())
    validation = json.loads((root / "negative-control-validation.stdout.json").read_text())
    trap = manifest["soname_trap"]
    assert validation["outcome"] == "verified"
    strict_validation = json.loads((root / "environment-control-validation.stdout.json").read_text())
    assert strict_validation["outcome"] == "verified" and strict_validation["altered_error_rows"] == [] and strict_validation["pinned_error_rows"] == []
    assert strict_validation["parseable_rows"] == 34 and strict_validation["parseable_divergence_count"] == 29
    assert len(summary["divergent_rows"]) == 29
    assert trap["variant_transcripts_equal_to_explicit_altered_z3"] == 68
    assert trap["variant_transcript_total"] == 68
    assert trap["same_divergent_row_set_as_explicit_altered_z3"] is True
    assert manifest["glibc"]["max_version_symbol_observed"] == "GLIBC_2.34"
    for name in manifest["glibc"]["evidence_files"]:
        assert (root / name).is_file()


def test_verify_omits_ld_library_path_when_unset(monkeypatch, tmp_path):
    captured = {}

    class Proc:
        stdout = '{"status":"success","diagnostics":[],"z3_version":"4.8.12.0"}'
        returncode = 0

    def fake_run(*args, **kwargs):
        captured.update(kwargs)
        return Proc()

    monkeypatch.setattr(c.subprocess, "run", fake_run)
    c.verify(tmp_path / "executor", "atom f(x: i64) -> i64\n requires: true;\n ensures: true;\n body: x\n", None)
    assert "LD_LIBRARY_PATH" not in captured["env"]


def test_verify_sets_ld_library_path_when_pinned(monkeypatch, tmp_path):
    captured = {}

    class Proc:
        stdout = '{"status":"success","diagnostics":[],"z3_version":"4.14.1.0"}'
        returncode = 0

    def fake_run(*args, **kwargs):
        captured.update(kwargs)
        return Proc()

    monkeypatch.setattr(c.subprocess, "run", fake_run)
    z3dir = tmp_path / "z3"
    z3dir.mkdir()
    c.verify(tmp_path / "executor", "atom f(x: i64) -> i64\n requires: true;\n ensures: true;\n body: x\n", z3dir)
    assert captured["env"]["LD_LIBRARY_PATH"] == str(z3dir)
