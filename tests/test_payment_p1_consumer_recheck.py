"""Negative-heavy consumer re-check tests for the real payment_ledger P1 accept lane."""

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
BUNDLE = ROOT / "evidence" / "decision-application-payment-p1"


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


def p1_row(obj):
    return next(r for r in obj["requirements"] if r["id"] == "P1")


def test_committed_payment_p1_bundle_verifies_clean():
    report, code = rda.recheck(BUNDLE)
    assert report["outcome"] == "verified", report["problems"]
    assert code == 0
    assert report["lane"] == "real_migration_payment_ledger"
    assert report["row"] == "P1"
    required = {
        "target_event_exact_binding",
        "accept_v0_command_shape",
        "revalidation_measured_success",
        "accept_canonical_wording",
        "accept_declared_change_surfaces",
        "accept_canonical_byte_reconstruction",
        "accept_traceability_divergence_exact",
        "accept_reqlinked_validation_divergence_exact",
        "packet_digest_reference_binding",
        "consumed_packet_retirement",
        "trust_report_digest_cascade",
    }
    assert required <= {c["check"] for c in report["checks"]}
    assert all(c["ok"] for c in report["checks"])


def test_tampered_event_body_sha_fails(bundle_copy):
    def mut(obj):
        obj["event"]["body_sha256"] = "0" * 64
    mutate_json(bundle_copy, "app_external-event.retrieval-recorded.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert {"event_body_digest", "target_event_exact_binding"} & failed_checks(report)


def test_wrong_actor_fails(bundle_copy):
    def mut(obj):
        obj["event"]["actor"] = "mallory"
    mutate_json(bundle_copy, "app_external-event.retrieval-recorded.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert {"actor_authorized", "target_event_exact_binding"} & failed_checks(report)


def test_stale_packet_digest_reference_fails(bundle_copy):
    def mut(obj):
        for ref in obj["digest_bound_references"]:
            if ref["label"] == "validation_evidence":
                ref["sha256"] = "0" * 64
    mutate_json(bundle_copy, "app_decision-packet.consumed.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "packet_digest_reference_binding" in failed_checks(report)


def test_hidden_non_target_row_edit_fails(bundle_copy):
    def mut(obj):
        row = next(r for r in obj["requirements"] if r["id"] == "P6")
        row["business_decision"] = "DECIDED — hidden cross-row edit"
    mutate_json(bundle_copy, "app_requirements.after.json", mut)
    mutate_json(bundle_copy, "requirements.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "accept_canonical_byte_reconstruction" in failed_checks(report)


def test_hidden_target_row_undeclared_field_edit_fails(bundle_copy):
    def mut(obj):
        p1_row(obj)["rationale"] = "hidden rationale edit"
    mutate_json(bundle_copy, "app_requirements.after.json", mut)
    mutate_json(bundle_copy, "requirements.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "accept_canonical_byte_reconstruction" in failed_checks(report)


def test_hidden_top_level_document_edit_fails(bundle_copy):
    def mut(obj):
        obj["candidate"] = "hidden top-level edit"
    mutate_json(bundle_copy, "app_requirements.after.json", mut)
    mutate_json(bundle_copy, "requirements.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "accept_canonical_byte_reconstruction" in failed_checks(report)


def test_hidden_traceability_linked_clause_edit_fails(bundle_copy):
    def mut(obj):
        row = next(r for r in obj["requirements"] if r["requirement_id"] == "REQ-P1")
        row["linked_clauses"][0]["clause_text"] = "amount >= 1"
    mutate_json(bundle_copy, "agent_traceability.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "accept_traceability_divergence_exact" in failed_checks(report)


def test_hidden_reqlinked_validation_edit_fails(bundle_copy):
    def mut(obj):
        row = next(r for r in obj["requirements"] if r["requirement_id"] == "REQ-P1")
        row["validation_rollup"] = "warning"
    mutate_json(bundle_copy, "spec_validation_current_reqlinked.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "accept_reqlinked_validation_divergence_exact" in failed_checks(report)


def test_noncanonical_decision_wording_fails(bundle_copy):
    def mut(obj):
        p1_row(obj)["decision"] = "human decision accept recorded without the canonical boundary"
    mutate_json(bundle_copy, "app_requirements.after.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "accept_canonical_wording" in failed_checks(report)
    assert "accept_canonical_byte_reconstruction" in failed_checks(report)


def test_noncanonical_business_decision_wording_fails(bundle_copy):
    def mut(obj):
        p1_row(obj)["business_decision"] = "DECIDED — adequacy established"
    mutate_json(bundle_copy, "app_requirements.after.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "accept_canonical_wording" in failed_checks(report)


def test_unscoped_or_noncanonical_evidence_boundary_fails(bundle_copy):
    def mut(obj):
        obj["evidence_boundary"] = obj["evidence_boundary"].replace(
            "no recorded human decision exists for the rows still recorded open/pending",
            "no recorded human decision exists",
        )
    mutate_json(bundle_copy, "app_requirements.after.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "accept_canonical_wording" in failed_checks(report)
    assert "accept_canonical_byte_reconstruction" in failed_checks(report)


def test_declared_row_change_mismatch_fails(bundle_copy):
    def mut(obj):
        obj["row_field_changes"][1]["after"] = "producer-declared text drift"
    mutate_json(bundle_copy, "app_application.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "accept_declared_change_surfaces" in failed_checks(report)


def test_declared_document_change_mismatch_fails(bundle_copy):
    def mut(obj):
        obj["document_field_changes"][0]["after"] = "producer-declared document drift"
    mutate_json(bundle_copy, "app_application.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "accept_declared_change_surfaces" in failed_checks(report)


def test_missing_measured_success_revalidation_fails(bundle_copy):
    def mut(obj):
        obj["revalidation"]["status"] = "not_measured"
    mutate_json(bundle_copy, "app_application.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "revalidation_measured_success" in failed_checks(report)


def test_per_file_revalidation_digest_mismatch_fails(bundle_copy):
    def mut(obj):
        obj["revalidation"]["per_file"][0]["spec_sha256"] = "0" * 64
    mutate_json(bundle_copy, "app_application.json", mut)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert "revalidation_measured_success" in failed_checks(report)


def test_contract_spec_change_breaks_revalidation_and_cascade(bundle_copy):
    path = bundle_copy / "mumei__payment_ledger.mm"
    path.write_bytes(path.read_bytes() + b"\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert {"revalidation_spec_identity", "pack_content_identity_cascade", "trust_report_digest_cascade"} & failed_checks(report)


def test_unretired_packet_fails(bundle_copy):
    path = bundle_copy / "producer_tree_payment.txt"
    path.write_bytes(path.read_bytes() + b"scenarios/real_migration_payment_ledger/decision_packets/P1.json\n")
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
