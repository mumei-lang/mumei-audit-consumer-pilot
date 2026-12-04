"""Negative-heavy tests for the decision-application consumer recheck (#100)."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import recheck_decision_application as rda

ROOT = Path(__file__).resolve().parent.parent
BUNDLE = ROOT / "evidence" / "decision-application-easter3-r2"


@pytest.fixture()
def bundle_copy(tmp_path):
    target = tmp_path / "bundle"
    shutil.copytree(BUNDLE, target)
    return target


def repin(bundle):
    """Recompute pin digests after mutation so pin integrity passes —
    isolates the target check from the pin layer."""
    pin_path = bundle / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    for entry in pin["files"]:
        path = bundle / entry["vendored"]
        if path.exists():
            entry["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    pin_path.write_text(json.dumps(pin, indent=2) + "\n")


def mutate_json(bundle, name, fn, repin_after=True):
    path = bundle / name
    obj = json.loads(path.read_text())
    fn(obj)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
    if repin_after:
        repin(bundle)


def run(bundle):
    report, _code = rda.recheck(bundle)
    return report


# ---------- positive control ----------

def test_committed_bundle_verifies_clean():
    report, code = rda.recheck()
    assert report["outcome"] == "verified", report["problems"][:3]
    assert code == 0
    assert len(report["checks"]) >= 25
    assert all(c["ok"] for c in report["checks"])
    # honesty fields present and explicit
    assert "producer-declared acquisition evidence" in report["chain_binding_basis"]
    assert report["packet_binding_source"].startswith("digest-bound")
    assert "never approval" in report["boundary"]


def test_missing_bundle_is_missing_evidence(tmp_path):
    report, code = rda.recheck(tmp_path / "nope")
    assert report["outcome"] == "missing_evidence"
    assert code == 2


# ---------- pin integrity ----------

def test_tampered_bytes_fail_pin_integrity(bundle_copy):
    path = bundle_copy / "requirements.json"
    blob = bytearray(path.read_bytes())
    blob[10] ^= 0xFF
    path.write_bytes(bytes(blob))
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert any("pin integrity" in p for p in report["problems"])


# ---------- event attacks ----------

def test_forged_actor_fails_closed(bundle_copy):
    def mut(obj):
        obj["event"]["actor"] = "mallory"
    mutate_json(bundle_copy, "app_external-event.retrieval-recorded.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert any("actor" in p.lower() for p in report["problems"])


def test_bot_actor_fails_closed(bundle_copy):
    def mut(obj):
        obj["event"]["actor"] = "devin-ai-integration[bot]"
    mutate_json(bundle_copy, "app_external-event.retrieval-recorded.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_edited_body_fails_digest(bundle_copy):
    def mut(obj):
        obj["event"]["body"] = obj["event"]["body"].replace("accept", "reject")
    mutate_json(bundle_copy, "app_external-event.retrieval-recorded.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert any("digest" in p or "command" in p for p in report["problems"])


def test_malformed_url_fails(bundle_copy):
    def mut(obj):
        obj["event"]["url"] = "https://evil.example.com/fake"
    mutate_json(bundle_copy, "app_external-event.retrieval-recorded.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert any("url" in p.lower() for p in report["problems"])


def test_swapped_event_bytes_breaks_application_binding(bundle_copy):
    # replace event record with one whose body digest internally matches but
    # whose bytes differ from what the application artifact pins
    path = bundle_copy / "app_external-event.retrieval-recorded.json"
    obj = json.loads(path.read_text())
    obj["retrieval"]["retrieved_at"] = "2026-12-05T00:00:00Z"
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert any("event-record digest mismatch" in p for p in report["problems"])


# ---------- duplicate keys / strict JSON ----------

def test_duplicate_keys_fail_closed(bundle_copy):
    path = bundle_copy / "requirements.json"
    text = path.read_text()
    # inject a duplicate top-level key
    dup = text.rstrip().rstrip("}") + ', "schema": "injected"}\n'
    path.write_text(dup)
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert any("duplicate" in p or "strict" in p.lower() for p in report["problems"])


# ---------- cross-row effects ----------

def test_hidden_cross_row_effect_fails_closed(bundle_copy):
    def mut(obj):
        for row in obj["requirements"]:
            if row.get("id") == "R1":
                row["status"] = "formalized"
    mutate_json(bundle_copy, "app_requirements.after.json", mut)
    # keep lane requirements in sync so landed-verbatim still passes — isolates the diff check
    shutil.copy(bundle_copy / "app_requirements.after.json", bundle_copy / "requirements.json")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert any("hidden cross-row" in p for p in report["problems"])


def test_wrong_r2_transition_fails(bundle_copy):
    def mut(obj):
        for row in obj["requirements"]:
            if row.get("id") == "R2":
                row["status"] = "needs_review"
    mutate_json(bundle_copy, "app_requirements.after.json", mut)
    shutil.copy(bundle_copy / "app_requirements.after.json", bundle_copy / "requirements.json")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_lane_requirements_diverged_from_after_state_fails(bundle_copy):
    def mut(obj):
        obj["candidate"] = "tampered-candidate"
    mutate_json(bundle_copy, "requirements.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert any("byte-identical" in p or "landed" in p for p in report["problems"])


# ---------- stale packet / targeting ----------

def test_stale_packet_wrong_row_fails(bundle_copy):
    def mut(obj):
        obj["requirement_id"] = "R7"
    mutate_json(bundle_copy, "app_decision-packet.consumed.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert any("packet" in p.lower() for p in report["problems"])


def test_packet_not_pending_state_fails(bundle_copy):
    def mut(obj):
        obj["state"] = "decided"
    mutate_json(bundle_copy, "app_decision-packet.consumed.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


# ---------- policy ----------

def test_missing_policy_actor_fails(bundle_copy):
    def mut(obj):
        obj["authorized_actors"] = ["someone-else"]
    mutate_json(bundle_copy, "policy_authorized_decision_actors.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


# ---------- approval upgrade laundering ----------

def test_approval_upgrade_in_traceability_fails(bundle_copy):
    def mut(obj):
        for row in obj["requirements"]:
            if row.get("requirement_id") == "REQ-R2":
                row["approval"]["state"] = "approved"
    mutate_json(bundle_copy, "agent_traceability.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_traceability_mirror_not_formalized_fails(bundle_copy):
    def mut(obj):
        for row in obj["requirements"]:
            if row.get("requirement_id") == "REQ-R2":
                row["status"] = "needs_review"
    mutate_json(bundle_copy, "agent_traceability.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


# ---------- digest cascade ----------

def test_pack_cascade_detects_tampered_validation(bundle_copy):
    # tamper a pack-pinned artifact and repin the bundle pin only — pack edge must catch it
    def mut(obj):
        obj["schema"] = obj.get("schema", "") + " "
    mutate_json(bundle_copy, "spec_validation_current_reqlinked.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert any("cascade" in p or "content-identity" in p for p in report["problems"])


def test_readiness_input_cascade_detects_tampering(bundle_copy):
    def mut(obj):
        obj["x"] = 1
    mutate_json(bundle_copy, "spec_refinement_candidates.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


# ---------- spec identity ----------

def test_spec_tampering_breaks_revalidation_identity(bundle_copy):
    path = bundle_copy / "mumei__easter3.mm"
    path.write_bytes(path.read_bytes() + b"\n-- tamper\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert any("spec" in p.lower() for p in report["problems"])


# ---------- fixture/retrieval distinction ----------

def test_retrieval_recorded_classification_required(bundle_copy):
    def mut(obj):
        obj["record_provenance"]["kind"] = "externally-verified"
    mutate_json(bundle_copy, "app_external-event.retrieval-recorded.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
