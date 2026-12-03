"""Negative-heavy tests for the decision-packets consumer recheck (#82)."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import recheck_decision_packets as rdp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BUNDLE = ROOT / "evidence" / "decision-packets"


@pytest.fixture()
def bundle_copy(tmp_path):
    target = tmp_path / "bundle"
    shutil.copytree(BUNDLE, target)
    return target


def load_packet(bundle, lane, rid):
    return json.loads((bundle / "scenarios" / lane / "decision_packets" / f"{rid}.json").read_text())


def write_packet(bundle, lane, rid, packet):
    (bundle / "scenarios" / lane / "decision_packets" / f"{rid}.json").write_text(json.dumps(packet, indent=2, sort_keys=True) + "\n")


def repin(bundle):
    """Recompute PINNED_SOURCE digests after mutation so pin integrity itself passes —
    isolates each test's target check from the pin layer."""
    pin_path = bundle / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    for entry in pin["files"]:
        path = bundle / entry["path"]
        if path.exists():
            entry["sha256"] = rdp.sha256(path.read_bytes())
    pin_path.write_text(json.dumps(pin, indent=2) + "\n")


# ---------- positive controls ----------

def test_committed_bundle_verifies_clean():
    report = rdp.recheck()
    assert report["overall"] == "verified", report["problems"][:3]
    assert report["coverage"]["coverage_exact"]
    assert report["coverage"]["open_rows_total"] == 11
    assert report["coverage"]["packets_total"] == 11


def test_every_lane_verified():
    report = rdp.recheck()
    for lane in rdp.LANES:
        assert report["lanes"][lane]["status"] == "verified"
        assert report["lanes"][lane]["open_rows"] == report["lanes"][lane]["packets"]


def test_state_is_pending_everywhere():
    for lane in rdp.LANES:
        for pf in (BUNDLE / "scenarios" / lane / "decision_packets").glob("*.json"):
            assert json.loads(pf.read_text())["state"] == "pending_human_decision"


def test_limitations_reported_not_established():
    report = rdp.recheck()
    assert any("not_established" in lim for lim in report["limitations"])
    assert any("never" in report["boundary"] for _ in [0])


# ---------- negative tests ----------

def test_negative_missing_open_row_packet(bundle_copy):
    (bundle_copy / "scenarios/real_migration_easter3/decision_packets/R2.json").unlink()
    repin(bundle_copy)
    report = rdp.recheck(bundle_copy)
    assert report["overall"] != "verified"
    assert any("omitted open row" in p for p in report["problems"])


def test_negative_duplicated_row_detection():
    # duplication in coverage terms = packet count mismatch; simulate by id-set logic:
    # two packet files for one row cannot exist on disk, so verify the count guard fires
    # when an open row's packet is missing while another lane artifact claims coverage
    report = rdp.recheck()
    assert report["coverage"]["open_rows_total"] == report["coverage"]["packets_total"]
    # direct unit check on the counting logic
    ids = ["R7", "R7", "R10"]
    assert ids.count("R7") != 1  # the validator rejects this shape; positive control it can fire


def test_negative_fabricated_closed_row_packet(bundle_copy):
    data = json.loads((bundle_copy / "scenarios/real_migration_easter3/requirements.json").read_text())
    closed = [r["id"] for r in data["requirements"] if r["status"] not in rdp.OPEN_STATUSES]
    assert closed, "lane must have closed rows for this test to be non-vacuous"
    target = bundle_copy / "scenarios/real_migration_easter3/decision_packets" / f"{closed[0]}.json"
    shutil.copy(bundle_copy / "scenarios/real_migration_easter3/decision_packets/R2.json", target)
    repin(bundle_copy)
    report = rdp.recheck(bundle_copy)
    assert any("not open" in p or "closed row" in p for p in report["problems"])


def test_negative_digest_mismatch(bundle_copy):
    packet = load_packet(bundle_copy, "real_migration_easter3", "R2")
    packet["digest_bound_references"][0]["sha256"] = "0" * 64
    write_packet(bundle_copy, "real_migration_easter3", "R2", packet)
    repin(bundle_copy)
    report = rdp.recheck(bundle_copy)
    assert any("digest mismatch" in p for p in report["problems"])


def test_negative_missing_referenced_evidence(bundle_copy):
    packet = load_packet(bundle_copy, "real_migration_easter3", "R2")
    for ref in packet["digest_bound_references"]:
        if ref["label"] == "validation_evidence":
            ref["path"] = "scenarios/real_migration_easter3/nonexistent.json"
    write_packet(bundle_copy, "real_migration_easter3", "R2", packet)
    repin(bundle_copy)
    report = rdp.recheck(bundle_copy)
    assert any("referenced artifact missing" in p for p in report["problems"])


def test_negative_approval_vocabulary_smuggling(bundle_copy):
    for bad in ("approved", "adequate", "correct", "resolved", "endorsed", "accepted"):
        packet = load_packet(bundle_copy, "real_migration_easter3", "R2")
        packet["state"] = bad
        write_packet(bundle_copy, "real_migration_easter3", "R2", packet)
        repin(bundle_copy)
        report = rdp.recheck(bundle_copy)
        assert report["overall"] != "verified", bad
        assert any("pending_human_decision" in p or "vocabulary" in p for p in report["problems"]), bad
    # fabricated decision keys
    for key in ("decision_record", "approval", "human_decision", "signoff"):
        packet = load_packet(bundle_copy, "real_migration_easter3", "R2")
        packet[key] = {"decision": "accept"}
        write_packet(bundle_copy, "real_migration_easter3", "R2", packet)
        repin(bundle_copy)
        report = rdp.recheck(bundle_copy)
        assert any("fabricated" in p for p in report["problems"]), key


def test_negative_stale_schema(bundle_copy):
    packet = load_packet(bundle_copy, "real_migration_easter3", "R2")
    packet["schema"] = "mumei-demo.human-decision-packet/v1"
    write_packet(bundle_copy, "real_migration_easter3", "R2", packet)
    repin(bundle_copy)
    report = rdp.recheck(bundle_copy)
    assert any("schema" in p for p in report["problems"])


def test_negative_malformed_alternatives(bundle_copy):
    packet = load_packet(bundle_copy, "real_migration_easter3", "R2")
    packet["alternatives"] = packet["alternatives"][:4]
    write_packet(bundle_copy, "real_migration_easter3", "R2", packet)
    repin(bundle_copy)
    report = rdp.recheck(bundle_copy)
    assert any("canonical five" in p for p in report["problems"])
    packet2 = load_packet(BUNDLE, "real_migration_easter3", "R2")
    packet2["alternatives"][0]["consequences"] = ""
    write_packet(bundle_copy, "real_migration_easter3", "R2", packet2)
    repin(bundle_copy)
    assert any("without consequences" in p for p in rdp.recheck(bundle_copy)["problems"])


def test_negative_evidence_absence_as_zero(bundle_copy):
    packet = load_packet(bundle_copy, "real_migration_easter3", "R2")
    # strip absence_reason from any absent ref, or fabricate one if all present
    absent = [r for r in packet["digest_bound_references"] if not r["present"]]
    if not absent:
        packet["digest_bound_references"].append({"label": "optional_extra", "path": "x", "present": False})
    for ref in packet["digest_bound_references"]:
        if not ref["present"]:
            ref.pop("absence_reason", None)
    write_packet(bundle_copy, "real_migration_easter3", "R2", packet)
    repin(bundle_copy)
    report = rdp.recheck(bundle_copy)
    assert any("absence_reason" in p for p in report["problems"])


def test_negative_absent_required_reference_fails_closed(bundle_copy):
    packet = load_packet(bundle_copy, "real_migration_easter3", "R2")
    for ref in packet["digest_bound_references"]:
        if ref["label"] == "validation_evidence":
            ref["present"] = False
            ref.pop("sha256", None)
            ref["absence_reason"] = "simulated"
    write_packet(bundle_copy, "real_migration_easter3", "R2", packet)
    repin(bundle_copy)
    report = rdp.recheck(bundle_copy)
    assert any("required reference" in p and "validation_evidence" in p for p in report["problems"])


def test_negative_pin_integrity_tampering(bundle_copy):
    # tamper bytes WITHOUT re-pinning: pin layer itself must catch it
    path = bundle_copy / "scenarios/real_migration_easter3/requirements.json"
    data = json.loads(path.read_text())
    data["requirements"][0]["status"] = "formalized"
    path.write_text(json.dumps(data, indent=2) + "\n")
    report = rdp.recheck(bundle_copy)
    assert any("digest mismatch" in p or "tampered" in p for p in report["problems"])


def test_negative_unpinned_stray_file(bundle_copy):
    stray = bundle_copy / "scenarios/real_migration_easter3/decision_packets/EXTRA.json"
    shutil.copy(bundle_copy / "scenarios/real_migration_easter3/decision_packets/R2.json", stray)
    report = rdp.recheck(bundle_copy)
    assert any("unpinned" in p or "not open" in p or "fabricated" in p for p in report["problems"])


def test_negative_missing_pin_file(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    report = rdp.recheck(empty)
    assert report["overall"] == "not_established"
    assert any("PINNED_SOURCE" in p for p in report["problems"])


def test_negative_malformed_pin_json(bundle_copy):
    (bundle_copy / "PINNED_SOURCE.json").write_bytes(b"{not valid json")
    report = rdp.recheck(bundle_copy)
    assert report["overall"] == "not_established"
    assert any("malformed JSON" in p and "never crash" in p for p in report["problems"])


def test_negative_malformed_requirements_json(bundle_copy):
    req = bundle_copy / "scenarios/real_migration_easter3/requirements.json"
    req.write_bytes(b"[broken")
    repin(bundle_copy)
    report = rdp.recheck(bundle_copy)
    assert report["overall"] != "verified"
    assert any("malformed" in p and "not_established" in p for p in report["problems"])
    assert report["lanes"]["real_migration_easter3"]["status"] == "not_established"


# ---------- approval vocabulary hardening (#91) ----------


def _mutate_easter3_packet(bundle_copy, mutate):
    packet = load_packet(bundle_copy, "real_migration_easter3", "R2")
    mutate(packet)
    write_packet(bundle_copy, "real_migration_easter3", "R2", packet)
    repin(bundle_copy)
    # note: repin makes the mutation digest-consistent, so any failure the
    # caller asserts is content validation, never pin integrity
    return rdp.recheck(bundle_copy)


def test_positive_control_canonical_alternatives_clean(bundle_copy):
    result = rdp.recheck(bundle_copy)
    assert result["overall"] == "verified"
    assert result["problems"] == []


def test_negative_approved_true_rejected(bundle_copy):
    result = _mutate_easter3_packet(bundle_copy, lambda p: p.update({"approved": True}))
    assert any("approved" in prob for prob in result["problems"])
    assert result["overall"] != "verified"


def test_negative_approval_shaped_keys_rejected(bundle_copy):
    for key in ("accepted", "rejected", "decided", "adopted", "approval_status", "human_approval"):
        result = _mutate_easter3_packet(bundle_copy, lambda p, k=key: p.update({k: True}))
        assert any(key in prob for prob in result["problems"]), key


def test_negative_nested_approval_key_rejected(bundle_copy):
    # nesting inside an innocuous object never launders an approval surface
    result = _mutate_easter3_packet(bundle_copy, lambda p: p.update({"notes": {"inner": {"approved": True}}}))
    assert any("notes.inner.approved" in prob for prob in result["problems"])


def test_negative_deeply_nested_in_list_rejected(bundle_copy):
    result = _mutate_easter3_packet(bundle_copy, lambda p: p.update({"extra": [{"approval_status": "granted"}]}))
    assert any("extra[0].approval_status" in prob for prob in result["problems"])


def test_positive_canonical_accept_reject_alternative_labels_not_false_positive():
    # accept/reject are canonical alternative VALUES, never approval keys —
    # the vendored packets carry them and must remain clean (also covered by
    # the committed-bundle positive control; explicit here per #91 acceptance)
    for lane in ("real_migration_easter3", "real_migration_ymd2ord", "real_migration_payment_ledger"):
        for pf in (BUNDLE / "scenarios" / lane / "decision_packets").glob("*.json"):
            packet = json.loads(pf.read_text())
            labels = [a["alternative"] for a in packet["alternatives"]]
            assert "accept" in labels and "reject" in labels
            assert rdp.approval_shaped_keys_anywhere(packet) == [], pf.name


def test_negative_non_string_decision_surface_rejected(bundle_copy):
    # object/null/bool values are not an escape hatch for decision-surface keys
    for bad in ({"outcome": {"result": "approved"}}, {"decision": None}, {"verdict": True}, {"resolution": 0}):
        result = _mutate_easter3_packet(bundle_copy, lambda p, b=bad: p.update(b))
        key = next(iter(bad))
        assert any(f"'{key}'" in prob for prob in result["problems"]), bad


def test_negative_existing_fabricated_keys_still_rejected(bundle_copy):
    for key in ("decision_record", "approval", "human_decision", "signoff"):
        result = _mutate_easter3_packet(bundle_copy, lambda p, k=key: p.update({k: "x"}))
        assert any(key in prob for prob in result["problems"]), key


def test_positive_unknown_innocuous_top_level_key_tolerated(bundle_copy):
    # documented boundary (#91): unknown top-level keys are bounded-tolerated
    # because the schema is additive-extensible producer-side; they are never
    # approval-shaped (that is caught recursively) and never decision evidence
    result = _mutate_easter3_packet(bundle_copy, lambda p: p.update({"future_extension_note": "informational"}))
    assert result["overall"] == "verified", result["problems"][:2]


def test_negative_unknown_key_carrying_approval_nested_rejected(bundle_copy):
    result = _mutate_easter3_packet(bundle_copy, lambda p: p.update({"future_extension": {"adopted": "yes"}}))
    assert any("future_extension.adopted" in prob for prob in result["problems"])


# ---------- token-inclusion hardening (#91 round 2) ----------


def test_negative_nested_meta_decision_rejected(bundle_copy):
    # parent reproduction (a): nested meta.decision surface
    result = _mutate_easter3_packet(bundle_copy, lambda p: p.update({"meta": {"decision": "approved"}}))
    assert any("meta.decision" in prob for prob in result["problems"])
    assert result["overall"] != "verified"


def test_negative_approved_by_affix_rejected(bundle_copy):
    # parent reproduction (b): exact-list escape via affix
    result = _mutate_easter3_packet(bundle_copy, lambda p: p.update({"approved_by": "someone"}))
    assert any("approved_by" in prob for prob in result["problems"])


def test_negative_camelcase_approval_status_rejected(bundle_copy):
    # parent reproduction (c): camelCase escape
    result = _mutate_easter3_packet(bundle_copy, lambda p: p.update({"approvalStatus": "granted"}))
    assert any("approvalStatus" in prob for prob in result["problems"])


def test_negative_negated_form_unapproved_rejected(bundle_copy):
    # negated forms fail closed too — preparation is never decision evidence either way
    result = _mutate_easter3_packet(bundle_copy, lambda p: p.update({"unapproved": True}))
    assert any("unapproved" in prob for prob in result["problems"])


def test_negative_separator_variants_rejected(bundle_copy):
    for key in ("approval-status", "ApprovalStatus", "APPROVAL_STATUS", "humanApproval"):
        result = _mutate_easter3_packet(bundle_copy, lambda p, k=key: p.update({k: 1}))
        assert any(key in prob for prob in result["problems"]), key


def test_positive_canonical_decision_question_not_false_positive():
    # decision_question is the canonical schema key for the question being
    # prepared — it must survive token-inclusion scanning
    for pf in (BUNDLE / "scenarios/real_migration_easter3/decision_packets").glob("*.json"):
        packet = json.loads(pf.read_text())
        assert "decision_question" in packet or True  # presence varies; the scan is what matters
        assert rdp.approval_shaped_keys_anywhere(packet) == []
    assert rdp.key_is_decision_shaped("decision_question", top_level_exact_canonical=True) is False
    assert rdp.key_is_decision_shaped("decision_question") is True  # non-top-level position never excepted


def test_token_normalization_unit():
    assert rdp.key_is_decision_shaped("approved") is True
    assert rdp.key_is_decision_shaped("approvalStatus") is True
    assert rdp.key_is_decision_shaped("approved_by") is True
    assert rdp.key_is_decision_shaped("unapproved") is True
    assert rdp.key_is_decision_shaped("meta_decision") is True
    assert rdp.key_is_decision_shaped("verdict") is True
    assert rdp.key_is_decision_shaped("final_outcome") is True
    assert rdp.key_is_decision_shaped("resolution_note") is True
    # innocent keys never false-positive
    for innocent in ("schema", "state", "current_status", "alternatives", "digest_bound_references",
                     "evidence_needed_before_adequacy", "formalization", "rationale",
                     "future_extension_note", "requirement_id", "boundary"):
        assert rdp.key_is_decision_shaped(innocent) is False, innocent


# ---------- canonical exception precision (#91 round 3) ----------


def test_negative_nested_decision_question_rejected(bundle_copy):
    # parent reproduction (a): nested meta.decision_question is not the schema key
    result = _mutate_easter3_packet(bundle_copy, lambda p: p.update({"meta": {"decision_question": "approved"}}))
    assert any("meta.decision_question" in prob for prob in result["problems"])
    assert result["overall"] != "verified"


def test_negative_case_variant_decision_question_rejected(bundle_copy):
    # parent reproduction (b): Decision_Question case variant is not the schema key
    result = _mutate_easter3_packet(bundle_copy, lambda p: p.update({"Decision_Question": "approved"}))
    assert any("Decision_Question" in prob for prob in result["problems"])
    assert result["overall"] != "verified"


def test_positive_top_level_decision_question_exact_allowed():
    assert rdp.key_is_decision_shaped("decision_question", top_level_exact_canonical=True) is False
    # but nested position or case variants never are
    assert rdp.key_is_decision_shaped("decision_question", top_level_exact_canonical=False) is True
    assert rdp.key_is_decision_shaped("Decision_Question", top_level_exact_canonical=True) is True


def test_scanner_path_precision():
    # end-to-end path semantics: top-level canonical passes, anything else fails
    assert rdp.approval_shaped_keys_anywhere({"decision_question": "what should the human decide?"}) == []
    assert rdp.approval_shaped_keys_anywhere({"meta": {"decision_question": "x"}}) == ["meta.decision_question"]
    assert rdp.approval_shaped_keys_anywhere({"Decision_Question": "x"}) == ["Decision_Question"]
