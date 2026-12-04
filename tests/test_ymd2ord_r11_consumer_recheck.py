"""Negative-heavy consumer re-check tests for the real ymd2ord R11 narrow_domain lane."""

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
BUNDLE = ROOT / "evidence" / "decision-application-ymd2ord-r11"


@pytest.fixture()
def bundle_copy(tmp_path):
    target = tmp_path / "bundle"
    shutil.copytree(BUNDLE, target)
    return target


def repin(bundle):
    pin_path = bundle / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    for entry in pin["files"]:
        path = bundle / entry["vendored"]
        if path.exists():
            entry["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    pin_path.write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")


def mutate_json(bundle, name, fn):
    path = bundle / name
    obj = json.loads(path.read_text())
    fn(obj)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
    repin(bundle)


def run(bundle):
    report, _code = rda.recheck(bundle)
    return report


def failed_checks(report):
    return {c["check"] for c in report["checks"] if not c["ok"]}


def test_committed_ymd2ord_r11_bundle_verifies_clean():
    report, code = rda.recheck(BUNDLE)
    assert report["outcome"] == "verified", report["problems"]
    assert code == 0
    assert report["lane"] == "real_migration_ymd2ord"
    assert report["row"] == "R11"
    required = {
        "revalidation_measured_success",
        "packet_digest_reference_binding",
        "consumed_packet_retirement",
        "frozen_traceability_pre_decision_pin",
        "frozen_traceability_divergence_exact",
        "trust_report_digest_cascade",
        "narrow_independent_recomputation",
        "narrow_mode_agreement",
    }
    assert required <= {c["check"] for c in report["checks"]}
    assert all(c["ok"] for c in report["checks"])


def test_tampered_event_body_sha_fails(bundle_copy):
    def mut(obj):
        obj["event"]["body_sha256"] = "0" * 64
    mutate_json(bundle_copy, "app_external-event.retrieval-recorded.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "event_body_digest" in failed_checks(report)


def test_wrong_actor_fails(bundle_copy):
    def mut(obj):
        obj["event"]["actor"] = "mallory"
    mutate_json(bundle_copy, "app_external-event.retrieval-recorded.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "actor_authorized" in failed_checks(report)


def test_stale_packet_digest_reference_fails(bundle_copy):
    def mut(obj):
        for ref in obj["digest_bound_references"]:
            if ref["label"] == "validation_evidence":
                ref["sha256"] = "0" * 64
    mutate_json(bundle_copy, "app_decision-packet.consumed.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "packet_digest_reference_binding" in failed_checks(report)


def test_hidden_linked_clause_edit_fails(bundle_copy):
    def mut(obj):
        row = next(r for r in obj["requirements"] if r["requirement_id"] == "REQ-R2")
        row["linked_clauses"][0]["clause_text"] = "month >= 2 && month <= 12"
    mutate_json(bundle_copy, "agent_traceability.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "frozen_traceability_divergence_exact" in failed_checks(report)


def test_frozen_encoding_mismatch_fails(bundle_copy):
    path = bundle_copy / "agent_traceability_after_epoch_refinement.frozen.json"
    path.write_bytes(path.read_bytes() + b"\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "frozen_traceability_pre_decision_pin" in failed_checks(report)


def test_frozen_added_key_mismatch_fails(bundle_copy):
    def mut(obj):
        obj["injected"] = True
    mutate_json(bundle_copy, "agent_traceability_after_epoch_refinement.frozen.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "frozen_traceability_pre_decision_pin" in failed_checks(report)


def test_extra_traceability_divergence_fails(bundle_copy):
    def mut(obj):
        row = next(r for r in obj["requirements"] if r["requirement_id"] == "REQ-R10")
        row["status"] = "formalized"
    mutate_json(bundle_copy, "agent_traceability.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "frozen_traceability_divergence_exact" in failed_checks(report)


def test_missing_measured_success_revalidation_fails(bundle_copy):
    def mut(obj):
        obj["revalidation"]["status"] = "not_measured"
    mutate_json(bundle_copy, "app_application.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "revalidation_measured_success" in failed_checks(report)


def test_spec_changed_under_confirmatory_narrow_fails(bundle_copy):
    path = bundle_copy / "mumei__ymd2ord.after.mm"
    path.write_bytes(path.read_bytes().replace(b"year >= 1970", b"year >= 1971", 1))
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert {"revalidation_spec_identity", "narrow_independent_recomputation"} & failed_checks(report)


def test_unretired_packet_fails(bundle_copy):
    path = bundle_copy / "producer_tree_ymd2ord.txt"
    path.write_bytes(path.read_bytes() + b"scenarios/real_migration_ymd2ord/decision_packets/R11.json\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "consumed_packet_retirement" in failed_checks(report)


def test_wrong_pack_digest_fails(bundle_copy):
    def mut(obj):
        entry = next(a for a in obj["artifacts"] if a["id"] == "requirements_artifact")
        entry["sha256"] = "0" * 64
    mutate_json(bundle_copy, "evidence__pack.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert {"pack_content_identity_cascade", "pack_requirements_pin", "trust_report_digest_cascade"} & failed_checks(report)


def test_wrong_trust_input_digest_fails(bundle_copy):
    def mut(obj):
        obj["inputs"]["requirements"]["sha256"] = "0" * 64
    mutate_json(bundle_copy, "readiness_report.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "trust_report_digest_cascade" in failed_checks(report)
    assert "readiness_input_digest_cascade" in failed_checks(report)
