import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import recheck_human_decision_ingestion as ingestion  # noqa: E402


@pytest.fixture
def repo(tmp_path):
    for rel in (Path(ingestion.ARTIFACT).parent, Path(ingestion.INPUT_BUNDLE)):
        shutil.copytree(ROOT / rel, tmp_path / rel)
    return tmp_path


def test_committed_ingestion_is_verified_offline():
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts/recheck_human_decision_ingestion.py"), str(ROOT)],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    result = json.loads(proc.stdout)
    assert result["outcome"] == "verified"
    assert "No independent authentication" in result["boundary"]
    assert "production acceptance" in result["boundary"]


def repin(repo, monkeypatch, raw):
    (repo / ingestion.ARTIFACT).write_bytes(raw)
    pin = repo / ingestion.PIN
    document = json.loads(pin.read_bytes())
    document.update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    pin_bytes = json.dumps(document).encode()
    pin.write_bytes(pin_bytes)
    monkeypatch.setattr(ingestion, "PIN_SHA256", hashlib.sha256(pin_bytes).hexdigest())


@pytest.mark.parametrize(("field", "value", "problem"), [
    ("schema", "mumei-demo.human-decision-ingestion/v1", "ingestion identity"),
    ("status", "approved", "ingestion identity"),
    ("report_only", 1, "ingestion identity"),
    ("boundary", "production acceptance established", "claim boundary"),
    ("external_event_chain_classification", "externally authenticated", "claim boundary"),
    ("approved", True, "unexpected key set"),
    ("decision_record.lane", "real_migration_ymd2ord", "event command"),
    ("decision_record.row", "R1", "event command"),
    ("decision_record.decision", "reject", "event command"),
    ("decision_record.rationale", "approved by the consumer", "event command"),
    ("decision_record.affected_rows", ["R1"], "event command"),
    ("decision_record.authority.class", "human-approved", "authority differs"),
    ("decision_record.authority.provenance.actor", "agent[bot]", "authority differs"),
    ("decision_record.authority.provenance.url", "https://github.com/mumei-lang/mumei-demo/issues/1#issuecomment-1",
     "authority differs"),
    ("decision_record.packet_binding.packet_sha256", "0" * 64, "packet binding differs"),
    ("decision_record.packet_binding.derivation", "authored by human", "packet binding differs"),
])
def test_semantic_tamper_fails_with_repaired_byte_pin(repo, monkeypatch, field, value, problem):
    report = json.loads((repo / ingestion.ARTIFACT).read_bytes())
    parent, _, key = field.rpartition(".")
    target = report
    if parent:
        for part in parent.split("."):
            target = target[part]
    target[key] = value
    repin(repo, monkeypatch, json.dumps(report).encode())
    result = ingestion.recheck(repo)
    assert result["outcome"] == "not_established"
    assert problem in result["problem"]


def test_coherently_rewritten_embedded_command_still_fails(repo, monkeypatch):
    report = json.loads((repo / ingestion.ARTIFACT).read_bytes())
    record = report["decision_record"]
    provenance = record["authority"]["provenance"]
    command = json.loads(provenance["decision_text"])
    command["rationale"] = record["rationale"] = "Different recorded reasoning."
    provenance["decision_text"] = json.dumps(command)
    provenance["decision_text_sha256"] = hashlib.sha256(provenance["decision_text"].encode()).hexdigest()
    repin(repo, monkeypatch, json.dumps(report).encode())
    result = ingestion.recheck(repo)
    assert result["outcome"] == "not_established"
    assert "event command" in result["problem"]


@pytest.mark.parametrize("replacement", [
    b'"report_only": false, "report_only": true',
    b'"report_only": NaN',
    b'"report_only": 1e999',
])
def test_ambiguous_json_fails_with_repaired_byte_pin(repo, monkeypatch, replacement):
    original = (repo / ingestion.ARTIFACT).read_bytes()
    repin(repo, monkeypatch, original.replace(b'"report_only": true', replacement))
    result = ingestion.recheck(repo)
    assert result["outcome"] == "not_established"
    assert "invalid strict JSON" in result["problem"]


def test_unrepaired_byte_change_is_rejected(repo):
    artifact = repo / ingestion.ARTIFACT
    artifact.write_bytes(artifact.read_bytes() + b" ")
    result = ingestion.recheck(repo)
    assert result["outcome"] == "not_established"
    assert "digest or byte count mismatch" in result["problem"]


@pytest.mark.parametrize("rel", [
    ingestion.ARTIFACT,
    ingestion.PIN,
    f"{ingestion.INPUT_BUNDLE}/PINNED_SOURCE.json",
    f"{ingestion.INPUT_BUNDLE}/{ingestion.INPUTS['event']}",
])
def test_missing_input_is_not_established(repo, rel):
    (repo / rel).unlink()
    assert ingestion.recheck(repo)["outcome"] == "not_established"


def test_symlinked_artifact_directory_is_rejected(repo):
    directory = (repo / ingestion.ARTIFACT).parent
    other = directory.with_name("other")
    directory.rename(other)
    directory.symlink_to(other, target_is_directory=True)
    result = ingestion.recheck(repo)
    assert result["outcome"] == "not_established"
    assert "symlink" in result["problem"]


def test_rewriting_existing_event_and_its_pin_cannot_retarget_recheck(repo):
    bundle = repo / ingestion.INPUT_BUNDLE
    event = bundle / ingestion.INPUTS["event"]
    event.write_bytes(event.read_bytes() + b" ")
    result = ingestion.recheck(repo)
    assert result["outcome"] == "not_established"
    assert "existing source digest mismatch" in result["problem"]
    pin = bundle / "PINNED_SOURCE.json"
    document = json.loads(pin.read_bytes())
    for entry in document["files"]:
        if entry["vendored"] == event.name:
            entry["sha256"] = hashlib.sha256(event.read_bytes()).hexdigest()
    pin.write_text(json.dumps(document), encoding="utf-8")
    result = ingestion.recheck(repo)
    assert result["outcome"] == "not_established"
    assert "existing decision application source pin mismatch" in result["problem"]
