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


# ---------- data-driven generalization (synthetic second lane) ----------

def synthesize_second_lane(bundle, lane="real_migration_payment", row="P1", trace="REQ-P1"):
    """Rewrite the vendored easter3 bundle into a coherent synthetic second
    lane — same machinery, different data. All digests re-pinned."""
    def load(name):
        return json.loads((bundle / name).read_text())
    def save(name, obj):
        (bundle / name).write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")

    for name in ("requirements.json", "app_requirements.after.json", "requirements.before.json"):
        obj = load(name)
        for r in obj["requirements"]:
            if r.get("id") == "R2":
                r["id"] = row
        save(name, obj)

    trace_obj = load("agent_traceability.json")
    for r in trace_obj["requirements"]:
        if r.get("requirement_id") == "REQ-R2":
            r["requirement_id"] = trace
    save("agent_traceability.json", trace_obj)

    event = load("app_external-event.retrieval-recorded.json")
    command = json.loads(event["event"]["body"])
    command["lane"] = lane
    command["requirement_id"] = row
    body = json.dumps(command, sort_keys=True)
    event["event"]["body"] = body
    import hashlib as hl
    event["event"]["body_sha256"] = hl.sha256(body.encode()).hexdigest()
    save("app_external-event.retrieval-recorded.json", event)

    app = load("app_application.json")
    app["lane"] = lane
    app["row"] = row
    diff = app["readiness_diff"]
    diff["before_open_rows"] = [row]
    diff["row_status_change"]["row"] = row
    save("app_application.json", app)

    packet = load("app_decision-packet.consumed.json")
    packet["lane"] = lane
    packet["requirement_id"] = row
    save("app_decision-packet.consumed.json", packet)

    # cascade digests must stay coherent — a real producer lane would carry
    # correct content-identity edges; recompute them for the synthetic surface
    app = load("app_application.json")
    ids = app["input_identities"]
    ids["event_record_sha256"] = hl.sha256((bundle / "app_external-event.retrieval-recorded.json").read_bytes()).hexdigest()
    save("app_application.json", app)

    pin0 = json.loads((bundle / "PINNED_SOURCE.json").read_text())
    by_producer = {e["producer_path"]: e["vendored"] for e in pin0["files"] if "revision" not in e}
    readiness = load("readiness_report.json")
    for ref in (readiness.get("inputs") or {}).values():
        if isinstance(ref, dict) and ref.get("path") in by_producer:
            ref["sha256"] = hl.sha256((bundle / by_producer[ref["path"]]).read_bytes()).hexdigest()
    save("readiness_report.json", readiness)

    pack = load("evidence__pack.json")
    for art in pack.get("artifacts") or []:
        vendored = by_producer.get(art.get("path"))
        if vendored and art.get("edge_class") == "content_identity":
            art["sha256"] = hl.sha256((bundle / vendored).read_bytes()).hexdigest()
    save("evidence__pack.json", pack)

    pin = json.loads((bundle / "PINNED_SOURCE.json").read_text())
    desc = pin["lane_descriptor"]
    desc["lane"] = lane
    desc["requirement_id"] = row
    desc["traceability_requirement_id"] = trace
    desc["before_open_rows"] = [row]
    (bundle / "PINNED_SOURCE.json").write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")
    repin(bundle)


def test_synthetic_second_lane_verifies_without_code_changes(bundle_copy):
    """The same engine validates a different lane/row surface purely from
    descriptor data — no harness edit. This is the generalization evidence."""
    synthesize_second_lane(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "verified", report["problems"][:3]
    assert report["lane"] == "real_migration_payment"
    assert report["row"] == "P1"


def test_descriptor_absent_fails_closed(bundle_copy):
    pin_path = bundle_copy / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    del pin["lane_descriptor"]
    pin_path.write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")
    report = run(bundle_copy)
    assert report["outcome"] == "not_established"
    assert "descriptor" in report["detail"]


def test_descriptor_unsupported_schema_version_fails_closed(bundle_copy):
    pin_path = bundle_copy / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    pin["lane_descriptor"]["schema"] = "mumei-audit-consumer-pilot.decision-application-lane-descriptor/v99"
    pin_path.write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")
    report = run(bundle_copy)
    assert report["outcome"] == "not_established"
    assert "unsupported" in report["detail"]


def test_descriptor_missing_keys_fails_closed(bundle_copy):
    pin_path = bundle_copy / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    del pin["lane_descriptor"]["artifact_names"]["pack"]
    pin_path.write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")
    report = run(bundle_copy)
    assert report["outcome"] == "not_established"


def test_descriptor_lane_mismatch_fails_closed(bundle_copy):
    """Descriptor claims a different lane than the artifacts carry — the
    command/application/packet bindings must fail closed."""
    pin_path = bundle_copy / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    pin["lane_descriptor"]["lane"] = "real_migration_other"
    pin_path.write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_descriptor_wrong_row_fails_closed(bundle_copy):
    pin_path = bundle_copy / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    pin["lane_descriptor"]["requirement_id"] = "R9"
    pin_path.write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_descriptor_transition_mismatch_fails_closed(bundle_copy):
    pin_path = bundle_copy / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    pin["lane_descriptor"]["expected_transition"]["before_status"] = "assumed"
    pin_path.write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_descriptor_pack_schema_mismatch_fails_closed(bundle_copy):
    pin_path = bundle_copy / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    pin["lane_descriptor"]["schemas"]["pack"] = "mumei-demo.other-pack/v0"
    pin_path.write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


# ---------- easter3 regression invariance ----------

def test_easter3_report_surface_unchanged_by_generalization():
    """Regression pin: the generalization slice must not alter the easter3
    lane's outcome, check surface, digests, or boundary wording."""
    report, code = rda.recheck()
    assert report["outcome"] == "verified"
    assert code == 0
    assert len(report["checks"]) == 31
    assert [c["check"] for c in report["checks"]] == [
        "pin_integrity", "strict_json_no_duplicate_keys", "event_schema",
        "event_retrieval_recorded_classification", "event_url_shape", "event_body_digest",
        "event_actor_present", "event_command_binding", "retrieval_metadata_acquisition_only",
        "application_schema", "application_lane_row", "application_decision_is_record",
        "application_event_digest_binding", "policy_schema", "application_policy_digest_binding",
        "actor_authorized", "revalidation_spec_identity", "readiness_diff_shape",
        "no_declared_cross_row_effects", "application_landed_verbatim", "independent_cross_row_diff",
        "r2_formalized_in_requirements", "traceability_mirror_formalized", "approval_never_upgraded",
        "pack_content_identity_cascade", "pack_requirements_pin", "readiness_input_digest_cascade",
        "readiness_packaging_only", "consumed_packet_targeting", "packet_retirement_note",
        "no_upgrade_laundering",
    ]
    assert all(c["ok"] for c in report["checks"])
    assert report["lane"] == "real_migration_easter3"
    assert report["row"] == "R2"
    assert report["boundary"] == (
        "independent consumer re-check establishes internal consistency and digest integrity of the "
        "producer-published evidence chain only — never approval, correctness, adequacy, business "
        "suitability, detection, or semantic equivalence; the decision remains a business/domain "
        "decision record"
    )
    assert report["packet_binding_source"] == "digest-bound vendored bytes — recomputed independently; never producer text"
    assert report["chain_binding_basis"].startswith("retrieval-recorded evidence is producer-declared acquisition evidence only")
    assert report["producer_revision"] == "64d9e5cfa17eff9604b3b4b12eb79944aea9ead3"


# ---------- producer_path containment (trust reconstruction writes) ----------
# The easter3 bundle never activates trust reconstruction (its lane descriptor
# carries no trust roles); the payment-l2 bundle does, so containment tests use
# it as the base fixture.

L2_BUNDLE = ROOT / "evidence" / "decision-application-payment-l2"


@pytest.fixture()
def l2_copy(tmp_path):
    target = tmp_path / "l2bundle"
    shutil.copytree(L2_BUNDLE, target)
    return target


def _l2_spec_after(pin):
    return (pin.get("lane_descriptor", {}).get("artifact_names") or {}).get("spec_after")


def _first_reconstructable_entry(pin):
    spec_after = _l2_spec_after(pin)
    for entry in pin["files"]:
        producer_path = entry.get("producer_path", "")
        if (
            "revision" not in entry
            and producer_path.startswith(("scenarios/", "scripts/"))
            and entry.get("vendored") != spec_after
        ):
            return entry
    return None


def _evil_pin_entry(bundle, evil_path):
    """Point one reconstructable pin entry at an unsafe producer path.

    Digests are re-pinned so the pin layer passes and the containment check
    is the isolated failure surface.
    """
    pin_path = bundle / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    target_entry = _first_reconstructable_entry(pin)
    assert target_entry is not None, "fixture must carry a reconstructable entry"
    target_entry["producer_path"] = evil_path
    pin_path.write_text(json.dumps(pin, indent=2) + "\n")
    repin(bundle)


def _containment_check(report):
    return next(c for c in report["checks"] if c["check"] == "trust_report_reconstruction_containment")


def test_payment_l2_trust_reconstruction_active_positive_control(l2_copy):
    report = run(l2_copy)
    names = [c["check"] for c in report["checks"]]
    assert "trust_report_digest_cascade" in names, "fixture must exercise the reconstruction path"
    assert "trust_report_reconstruction_containment" in names
    assert _containment_check(report)["ok"]


@pytest.mark.parametrize(
    "evil_path",
    [
        "scenarios/../../evil",
        "scripts/../../../tmp/x",
        "scenarios//x",
        "scenarios/./x",
        "scenarios/..\\x",
    ],
    ids=["dotdot-scenarios", "dotdot-scripts", "empty-component", "dot-component", "backslash"],
)
def test_unsafe_producer_path_fails_closed(l2_copy, evil_path):
    _evil_pin_entry(l2_copy, evil_path)
    report = run(l2_copy)
    containment = _containment_check(report)
    assert not containment["ok"], containment
    assert report["outcome"] != "verified"


def test_absolute_producer_path_is_never_written(l2_copy, tmp_path):
    # An absolute path never carries the scenarios//scripts/ prefix, so it is
    # not part of the reconstruction set at all: the engine must not write it
    # anywhere. (Prefix-carrying traversal variants are covered by the
    # fail-closed parametrized tests above.)
    _evil_pin_entry(l2_copy, "/etc/poc_absolute_marker")
    run(l2_copy)
    assert not Path("/etc/poc_absolute_marker").exists()
    stray = list(tmp_path.glob("**/poc_absolute_marker"))
    assert stray == []


def test_traversal_write_never_lands_outside_tempdir(l2_copy, tmp_path):
    _evil_pin_entry(l2_copy, "scenarios/../poc_escape_marker")
    report = run(l2_copy)
    assert not _containment_check(report)["ok"]
    stray = list(tmp_path.glob("**/poc_escape_marker"))
    assert stray == [], f"traversal write landed at {stray}"
    import tempfile
    assert not (Path(tempfile.gettempdir()) / "poc_escape_marker").exists()


def test_contained_producer_relpath_unit():
    assert rda.contained_producer_relpath("scenarios/x/y.mm") == "scenarios/x/y.mm"
    assert rda.contained_producer_relpath("scripts/a.py") == "scripts/a.py"
    for bad in (
        "scenarios/../../evil",
        "scripts/../x",
        "/absolute",
        "scenarios//double",
        "scenarios/./dot",
        "scenarios/..",
        "scenarios\\x",
        "",
        None,
        42,
        "scenarios/x\x00y",
    ):
        assert rda.contained_producer_relpath(bad) is None, bad


def test_duplicate_producer_path_fails_closed(l2_copy):
    pin_path = l2_copy / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    dup_source = _first_reconstructable_entry(pin)
    assert dup_source is not None
    pin["files"].append(dict(dup_source))
    pin_path.write_text(json.dumps(pin, indent=2) + "\n")
    repin(l2_copy)
    report = run(l2_copy)
    assert not _containment_check(report)["ok"]


def _craft_entries(bundle, crafted_paths, position="front"):
    """Rewrite reconstructable pin entries so they carry exactly the crafted
    producer paths (in the given order), keeping vendored blobs intact."""
    pin_path = bundle / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    spec_after = _l2_spec_after(pin)
    recon = [
        e for e in pin["files"]
        if "revision" not in e
        and e.get("producer_path", "").startswith(("scenarios/", "scripts/"))
        and e.get("vendored") != spec_after
    ]
    assert len(recon) >= len(crafted_paths), "fixture must carry enough reconstructable entries"
    keep = recon[: len(crafted_paths)]
    for entry, path in zip(keep, crafted_paths):
        entry["producer_path"] = path
    others = [e for e in pin["files"] if e not in keep]
    if position == "front":
        pin["files"] = list(keep) + others
    else:
        pin["files"] = others + list(keep)
    pin_path.write_text(json.dumps(pin, indent=2) + "\n")
    repin(bundle)


def test_late_violation_writes_nothing_before_it(l2_copy):
    # Valid entry first, traversal entry second: the two-phase rule must
    # validate everything before writing anything, so the valid entry is
    # never written either.
    _craft_entries(l2_copy, ["scenarios/ok/x.mm", "scenarios/../../evil"])
    # Non-vacuous observation point: the reconstruction writes exclusively
    # through evidence_containment.safe_write_bytes (os.link/open based, so
    # a Path.write_bytes mock would observe nothing and pass vacuously).
    # Wrap the canonical helper itself and count invocations — if the
    # two-phase rule regresses and the valid entry is written before the
    # violation is seen, exactly one call happens here.
    from unittest import mock

    import evidence_containment

    write_calls = []
    real_safe_write = evidence_containment.safe_write_bytes

    def counting_safe_write(root, rel, data, atomic=True):
        write_calls.append(rel)
        return real_safe_write(root, rel, data, atomic=atomic)

    with mock.patch.object(evidence_containment, "safe_write_bytes", counting_safe_write):
        report = run(l2_copy)
    assert not _containment_check(report)["ok"]
    assert write_calls == [], f"partial writes happened before the violation: {write_calls}"


@pytest.mark.parametrize(
    "paths",
    [
        ["scenarios/a", "scenarios/a/b"],
        ["scenarios/a/b", "scenarios/a"],
    ],
    ids=["file-then-nested", "nested-then-file"],
)
def test_file_directory_prefix_conflict_fails_closed(l2_copy, paths):
    # Either order must fail closed through the containment check — never an
    # order-dependent FileExistsError traceback.
    _craft_entries(l2_copy, paths)
    report = run(l2_copy)  # raises if the reconstruction crashes
    assert not _containment_check(report)["ok"]
    assert report["outcome"] != "verified"


def test_valid_nested_reconstruction_positive_control(l2_copy):
    # Deeply nested valid paths whose intermediate directories are not
    # themselves pin entries reconstruct without a containment violation.
    _craft_entries(l2_copy, ["scenarios/x/y/z1.mm", "scenarios/x/y/z2.mm"])
    report = run(l2_copy)
    assert _containment_check(report)["ok"]
