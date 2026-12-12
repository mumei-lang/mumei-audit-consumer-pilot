import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import validate_iteration2_replay_sidecar as sidecar


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pin(root, rel, data):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return {"path": rel, "sha256": sha(data), "byte_count": len(data)}


def make_sidecar(root):
    root.mkdir(exist_ok=True)
    doc = {
        "schema": sidecar.SCHEMA,
        "target_bundle": {"path": "evidence/iteration2-real-bundles/round2", "plan_digest": "8" * 64, "producer_revision": "b3584cb7f30d663e596020c39f1681090656db3f"},
        "executor": {**pin(root, "executor/mumei", b"mock-binary"), "binary_version": "0.7.3", "source_commit": "e" * 40},
        "ports": [{"id": "PY05-D01", "run": 1, "buggy": pin(root, "ports/PY05-D01/buggy.mm", b"buggy"), "fixed": pin(root, "ports/PY05-D01/fixed.mm", b"fixed")}],
        "witnesses": {"manifest": pin(root, "witnesses/manifest.json", b"{}"), "entries": [{"defect_id": "PY05-D01", **pin(root, "witnesses/PY05-D01/replay.json", b"{}")}]},
        "invocation": {"input_filename": "case.mm", "command": sidecar.COMMAND, "timeout_seconds": 120, "working_directory": "consumer-created-empty-temporary-directory", "stdout_format": "mumei-verify-json-v0"},
        "platform": {"os": "linux", "arch": "x86_64", "environment": "clean-allowlist", "network": "disabled", "filesystem_writes": "temporary-output-root-only"},
    }
    (root / "REPLAY_SIDECAR.json").write_text(json.dumps(doc, sort_keys=True))
    return doc


def rewrite(root, doc):
    (root / "REPLAY_SIDECAR.json").write_text(json.dumps(doc, sort_keys=True))


def test_valid_sidecar_verified(tmp_path):
    root = tmp_path / "sidecar"
    make_sidecar(root)
    result, code = sidecar.validate(root)
    assert code == 0 and result["outcome"] == "verified", result["problems"]


def test_missing_manifest_fails(tmp_path):
    result, code = sidecar.validate(tmp_path)
    assert code == 1 and "sidecar: REPLAY_SIDECAR.json absent" in result["problems"]


def test_executor_digest_mismatch_fails(tmp_path):
    root = tmp_path / "sidecar"
    doc = make_sidecar(root)
    doc["executor"]["sha256"] = "0" * 64
    rewrite(root, doc)
    result, code = sidecar.validate(root)
    assert code == 1 and "executor: sha256 mismatch" in result["problems"]


def test_port_byte_count_mismatch_fails(tmp_path):
    root = tmp_path / "sidecar"
    doc = make_sidecar(root)
    doc["ports"][0]["buggy"]["byte_count"] += 1
    rewrite(root, doc)
    result, code = sidecar.validate(root)
    assert code == 1 and "ports[0].buggy: byte_count mismatch" in result["problems"]


def test_path_escape_fails(tmp_path):
    root = tmp_path / "sidecar"
    doc = make_sidecar(root)
    doc["executor"]["path"] = "../outside"
    rewrite(root, doc)
    result, code = sidecar.validate(root)
    assert code == 1 and any("executor:" in m and ("strict contained POSIX relpath" in m or "escapes" in m) for m in result["problems"])


def test_duplicate_port_fails(tmp_path):
    root = tmp_path / "sidecar"
    doc = make_sidecar(root)
    doc["ports"].append(dict(doc["ports"][0]))
    rewrite(root, doc)
    result, code = sidecar.validate(root)
    assert code == 1 and "ports[1]: duplicate cohort key" in result["problems"]


def test_invocation_contract_mutation_fails(tmp_path):
    root = tmp_path / "sidecar"
    doc = make_sidecar(root)
    doc["invocation"]["timeout_seconds"] = 60
    rewrite(root, doc)
    result, code = sidecar.validate(root)
    assert code == 1 and "invocation.timeout_seconds: 120 required" in result["problems"]


def test_platform_contract_mutation_fails(tmp_path):
    root = tmp_path / "sidecar"
    doc = make_sidecar(root)
    doc["platform"]["network"] = "enabled"
    rewrite(root, doc)
    result, code = sidecar.validate(root)
    assert code == 1 and "platform: exact sandbox contract mismatch" in result["problems"]


def test_duplicate_json_key_fails(tmp_path):
    root = tmp_path / "sidecar"
    make_sidecar(root)
    text = (root / "REPLAY_SIDECAR.json").read_text()
    (root / "REPLAY_SIDECAR.json").write_text(text.replace('"schema"', '"schema"', 1)[:-1] + ',"schema":"x"}')
    result, code = sidecar.validate(root)
    assert code == 1 and any("duplicate key schema" in p for p in result["problems"])
