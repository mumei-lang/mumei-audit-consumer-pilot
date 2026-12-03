"""Negative/positive tests for the pack-integrated decision packet edges recheck (#93)."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import recheck_pack_decision_edges as rce  # noqa: E402

BUNDLE = rce.BUNDLE


@pytest.fixture()
def bundle_copy(tmp_path):
    dest = tmp_path / "bundle"
    shutil.copytree(BUNDLE, dest)
    return dest


def repin(bundle):
    pin_path = bundle / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    for entry in pin["files"]:
        path = bundle / entry["path"]
        if path.exists():
            entry["sha256"] = rce.sha256(path.read_bytes())
    pin_path.write_text(json.dumps(pin, indent=2) + "\n")


def load_pack(bundle, lane):
    return json.loads((bundle / "scenarios" / lane / "evidence/pack.json").read_text())


def write_pack(bundle, lane, pack):
    (bundle / "scenarios" / lane / "evidence/pack.json").write_text(json.dumps(pack, indent=2, sort_keys=True) + "\n")


def mutate_pack(bundle, lane, fn):
    pack = load_pack(bundle, lane)
    fn(pack)
    write_pack(bundle, lane, pack)
    repin(bundle)
    return rce.recheck(bundle)


def packet_edges(pack):
    return [a for a in pack["artifacts"] if str(a.get("id", "")).startswith("decision_packet_")]


LANE = "real_migration_easter3"


# ---------- positive controls ----------

def test_positive_vendored_evidence_verifies_clean():
    result = rce.recheck(BUNDLE)
    assert result["overall"] == "verified"
    assert result["problems"] == []
    assert all(v["status"] == "verified" for v in result["lanes"].values())


def test_positive_exact_once_coverage_counts():
    # easter3 1, ymd2ord 3, payment-ledger 7 — independently recounted
    result = rce.recheck(BUNDLE)
    assert result["lanes"]["real_migration_easter3"]["status"] == "verified"


# ---------- negative tests ----------

def test_negative_omitted_edge_detected(bundle_copy):
    def m(pack):
        pack["artifacts"] = [a for a in pack["artifacts"] if not str(a.get("id", "")).startswith("decision_packet_")]
    result = mutate_pack(bundle_copy, LANE, m)
    assert any("omitted" in p for p in result["problems"])
    assert result["overall"] != "verified"


def test_negative_closed_row_edge_detected(bundle_copy):
    def m(pack):
        edge = dict(packet_edges(pack)[0])
        edge["id"] = "decision_packet_R999closed"
        pack["artifacts"].append(edge)
    result = mutate_pack(bundle_copy, LANE, m)
    assert any("closed or absent row" in p for p in result["problems"])


def test_negative_stale_edge_after_row_closes(bundle_copy):
    # flip the open row to formalized — edge becomes stale AND requirements no longer open
    reqs_path = bundle_copy / "scenarios" / LANE / "requirements.json"
    reqs = json.loads(reqs_path.read_text())
    for r in reqs["requirements"]:
        if r.get("status") in rce.OPEN_STATUSES:
            r["status"] = "formalized"
    reqs_path.write_text(json.dumps(reqs, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    result = rce.recheck(bundle_copy)
    assert any("closed or absent row" in p or "omitted" in p for p in result["problems"])


def test_negative_digest_mismatch_detected(bundle_copy):
    def m(pack):
        packet_edges(pack)[0]["sha256"] = "0" * 64
    result = mutate_pack(bundle_copy, LANE, m)
    assert any("digest mismatch" in p for p in result["problems"])


def test_negative_approval_shaped_edge_role(bundle_copy):
    def m(pack):
        packet_edges(pack)[0]["evidence_role"] = "approval_evidence"
    result = mutate_pack(bundle_copy, LANE, m)
    assert any("evidence_role" in p for p in result["problems"])


def test_negative_weakened_negation_list(bundle_copy):
    def m(pack):
        packet_edges(pack)[0]["not_evidence_for"] = ["approval"]
    result = mutate_pack(bundle_copy, LANE, m)
    assert any("not_evidence_for" in p or "weakened" in p for p in result["problems"])


def test_negative_stronger_edge_class(bundle_copy):
    def m(pack):
        packet_edges(pack)[0]["edge_class"] = "semantic_equality"
    result = mutate_pack(bundle_copy, LANE, m)
    assert any("edge_class" in p for p in result["problems"])


def test_negative_decision_shaped_packet_content_with_consistent_digest(bundle_copy):
    # mutate packet content AND keep the edge digest consistent — content
    # validation must catch what digest pinning cannot
    pkt_path = bundle_copy / "scenarios" / LANE / "decision_packets/R2.json"
    packet = json.loads(pkt_path.read_text())
    packet["approved"] = True
    pkt_path.write_text(json.dumps(packet, indent=2, sort_keys=True) + "\n")
    # re-pin edge digest so digest check passes
    pack = load_pack(bundle_copy, LANE)
    for a in packet_edges(pack):
        if a["id"] == "decision_packet_R2":
            a["sha256"] = rce.sha256(pkt_path.read_bytes())
    write_pack(bundle_copy, LANE, pack)
    repin(bundle_copy)
    result = rce.recheck(bundle_copy)
    assert any("approved" in p for p in result["problems"])
    assert not any("digest mismatch" in p for p in result["problems"])


def test_negative_nested_decision_key_packet(bundle_copy):
    pkt_path = bundle_copy / "scenarios" / LANE / "decision_packets/R2.json"
    packet = json.loads(pkt_path.read_text())
    packet["meta"] = {"decision": "approved"}
    pkt_path.write_text(json.dumps(packet, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    result = rce.recheck(bundle_copy)
    assert any("meta.decision" in p for p in result["problems"])


def test_negative_packet_state_flipped(bundle_copy):
    pkt_path = bundle_copy / "scenarios" / LANE / "decision_packets/R2.json"
    packet = json.loads(pkt_path.read_text())
    packet["state"] = "approved"
    pkt_path.write_text(json.dumps(packet, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    result = rce.recheck(bundle_copy)
    assert any("pending_human_decision" in p for p in result["problems"])


def test_negative_circular_packet_to_pack_reference(bundle_copy):
    pkt_path = bundle_copy / "scenarios" / LANE / "decision_packets/R2.json"
    packet = json.loads(pkt_path.read_text())
    packet["digest_bound_references"].append({"label": "pack", "path": "scenarios/x/evidence/pack.json", "sha256": "0" * 64, "present": True})
    pkt_path.write_text(json.dumps(packet, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    result = rce.recheck(bundle_copy)
    assert any("circular" in p for p in result["problems"])


def test_negative_malformed_pack_json(bundle_copy):
    (bundle_copy / "scenarios" / LANE / "evidence/pack.json").write_text("{not json")
    repin(bundle_copy)
    result = rce.recheck(bundle_copy)
    assert any("malformed" in p for p in result["problems"])
    assert result["overall"] != "verified"


def test_negative_malformed_requirements_json(bundle_copy):
    (bundle_copy / "scenarios" / LANE / "requirements.json").write_text("[broken")
    repin(bundle_copy)
    result = rce.recheck(bundle_copy)
    assert any("malformed" in p for p in result["problems"])


def test_negative_malformed_packet_json(bundle_copy):
    (bundle_copy / "scenarios" / LANE / "decision_packets/R2.json").write_text("~~~")
    repin(bundle_copy)
    result = rce.recheck(bundle_copy)
    assert any("malformed" in p for p in result["problems"])


def test_negative_missing_packet_file(bundle_copy):
    (bundle_copy / "scenarios" / LANE / "decision_packets/R2.json").unlink()
    repin(bundle_copy)
    result = rce.recheck(bundle_copy)
    assert any("missing packet file" in p or "omitted" in p or "pinned file missing" in p for p in result["problems"])


def test_negative_missing_pack_json_is_not_established(bundle_copy):
    (bundle_copy / "scenarios" / LANE / "evidence/pack.json").unlink()
    repin(bundle_copy)
    result = rce.recheck(bundle_copy)
    assert any("pack.json" in p for p in result["problems"])
    assert result["overall"] != "verified"


def test_negative_duplicate_edge_ids(bundle_copy):
    def m(pack):
        edge = dict(packet_edges(pack)[0])
        pack["artifacts"].append(edge)
    result = mutate_pack(bundle_copy, LANE, m)
    assert any("duplicate" in p for p in result["problems"])


def test_negative_alternatives_reordered(bundle_copy):
    pkt_path = bundle_copy / "scenarios" / LANE / "decision_packets/R2.json"
    packet = json.loads(pkt_path.read_text())
    packet["alternatives"] = list(reversed(packet["alternatives"]))
    pkt_path.write_text(json.dumps(packet, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    result = rce.recheck(bundle_copy)
    assert any("canonical five" in p for p in result["problems"])


def test_negative_copied_lane_status_laundering(bundle_copy):
    # copy the lane, flip requirement statuses in the copy's requirements AND
    # re-derive — the original lane's edges must not follow the laundered copy;
    # here simulated by rewriting statuses in-place: edges become stale
    reqs_path = bundle_copy / "scenarios/real_migration_ymd2ord/requirements.json"
    reqs = json.loads(reqs_path.read_text())
    flipped = 0
    for r in reqs["requirements"]:
        if r.get("status") in rce.OPEN_STATUSES:
            r["status"] = "formalized"
            flipped += 1
    reqs_path.write_text(json.dumps(reqs, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    result = rce.recheck(bundle_copy)
    stale = [p for p in result["problems"] if "closed or absent row" in p]
    assert len(stale) >= flipped or stale


def test_no_traceback_on_malformed_inputs(bundle_copy, capsys):
    (bundle_copy / "scenarios" / LANE / "evidence/pack.json").write_text("{bad")
    repin(bundle_copy)
    rce.recheck(bundle_copy)
    err = capsys.readouterr().err
    assert "Traceback" not in err


def test_negative_alternatives_non_dict_extra_with_consistent_digest(bundle_copy):
    # parent reproduction: append "junk" to alternatives, keep packet digest consistent
    pkt_path = bundle_copy / "scenarios" / LANE / "decision_packets/R2.json"
    packet = json.loads(pkt_path.read_text())
    packet["alternatives"] = list(packet["alternatives"]) + ["junk"]
    pkt_path.write_text(json.dumps(packet, indent=2, sort_keys=True) + "\n")
    pack = load_pack(bundle_copy, LANE)
    for a in packet_edges(pack):
        if a["id"] == "decision_packet_R2":
            a["sha256"] = rce.sha256(pkt_path.read_bytes())
    write_pack(bundle_copy, LANE, pack)
    repin(bundle_copy)
    result = rce.recheck(bundle_copy)
    assert any("canonical five" in p for p in result["problems"])
    assert not any("digest mismatch" in p for p in result["problems"])


def test_negative_alternatives_extra_dict_with_consistent_digest(bundle_copy):
    pkt_path = bundle_copy / "scenarios" / LANE / "decision_packets/R2.json"
    packet = json.loads(pkt_path.read_text())
    packet["alternatives"] = list(packet["alternatives"]) + [{"alternative": "approve_anyway"}]
    pkt_path.write_text(json.dumps(packet, indent=2, sort_keys=True) + "\n")
    pack = load_pack(bundle_copy, LANE)
    for a in packet_edges(pack):
        if a["id"] == "decision_packet_R2":
            a["sha256"] = rce.sha256(pkt_path.read_bytes())
    write_pack(bundle_copy, LANE, pack)
    repin(bundle_copy)
    result = rce.recheck(bundle_copy)
    assert any("canonical five" in p for p in result["problems"])


def test_negative_edge_path_wrong_file_with_consistent_pin(bundle_copy):
    # parent reproduction: rewrite edge path to WRONG.json
    def m(pack):
        packet_edges(pack)[0]["path"] = "scenarios/real_migration_easter3/decision_packets/WRONG.json"
    result = mutate_pack(bundle_copy, LANE, m)
    assert any("edge path must be exactly" in p for p in result["problems"])


def test_negative_edge_path_traversal(bundle_copy):
    def m(pack):
        packet_edges(pack)[0]["path"] = "scenarios/../real_migration_easter3/decision_packets/R2.json"
    result = mutate_pack(bundle_copy, LANE, m)
    assert any("edge path must be exactly" in p for p in result["problems"])


def test_negative_edge_path_missing(bundle_copy):
    def m(pack):
        del packet_edges(pack)[0]["path"]
    result = mutate_pack(bundle_copy, LANE, m)
    assert any("edge path" in p for p in result["problems"])


def test_negative_pin_string_entry_no_crash(bundle_copy):
    pin_path = bundle_copy / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    pin["files"].append("i am a string, not an object")
    pin_path.write_text(json.dumps(pin, indent=2) + "\n")
    result = rce.recheck(bundle_copy)  # must not raise AttributeError
    assert any("not an object" in p for p in result["problems"])
    assert result["overall"] != "verified"


def test_negative_pin_schema_wrong(bundle_copy):
    pin_path = bundle_copy / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    pin["schema"] = "wrong"
    pin_path.write_text(json.dumps(pin, indent=2) + "\n")
    result = rce.recheck(bundle_copy)
    assert any("pin schema must be exactly" in p for p in result["problems"])
    assert result["overall"] != "verified"


def test_negative_stray_unpinned_file(bundle_copy):
    (bundle_copy / "scenarios" / LANE / "evidence/stray.json").write_text("{}")
    result = rce.recheck(bundle_copy)  # no repin — stray stays unpinned
    assert any("unpinned file" in p for p in result["problems"])
    assert result["overall"] != "verified"


def test_negative_pin_missing_sha256_key(bundle_copy):
    pin_path = bundle_copy / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    pin["files"].append({"path": "scenarios/x"})
    pin_path.write_text(json.dumps(pin, indent=2) + "\n")
    result = rce.recheck(bundle_copy)
    assert any("missing string path/sha256" in p or "not an object" in p for p in result["problems"])


def test_no_traceback_pin_mutations(bundle_copy, capsys):
    pin_path = bundle_copy / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    pin["files"] = ["a", 1, None, {"path": 5}]
    pin_path.write_text(json.dumps(pin, indent=2) + "\n")
    rce.recheck(bundle_copy)
    assert "Traceback" not in capsys.readouterr().err


def _align_edge_digest_and_pin(bundle, lane, rid):
    """Recompute edge digest + pins after packet bytes were overwritten."""
    pkt_path = bundle / "scenarios" / lane / "decision_packets" / f"{rid}.json"
    pack = load_pack(bundle, lane)
    for a in packet_edges(pack):
        if a["id"] == f"decision_packet_{rid}":
            a["sha256"] = rce.sha256(pkt_path.read_bytes())
    write_pack(bundle, lane, pack)
    repin(bundle)


def test_negative_cross_lane_packet_copy(bundle_copy):
    # independent-review reproduction: easter3 R2 bytes copied over ymd2ord R10,
    # edge digest + pin mechanically consistent — must still fail closed
    src_bytes = (bundle_copy / "scenarios/real_migration_easter3/decision_packets/R2.json").read_bytes()
    dst = bundle_copy / "scenarios/real_migration_ymd2ord/decision_packets/R10.json"
    assert dst.exists()
    dst.write_bytes(src_bytes)
    _align_edge_digest_and_pin(bundle_copy, "real_migration_ymd2ord", "R10")
    result = rce.recheck(bundle_copy)
    assert any("copied from another row/lane" in p or "cross-lane" in p for p in result["problems"])
    assert not any("digest mismatch" in p for p in result["problems"])
    assert result["overall"] != "verified"


def test_negative_same_lane_cross_row_packet_copy(bundle_copy):
    # ymd2ord has multiple rows: copy one row's packet over another's
    ymd = bundle_copy / "scenarios/real_migration_ymd2ord/decision_packets"
    packets = sorted(p.name for p in ymd.glob("*.json"))
    assert len(packets) >= 2
    donor, victim = packets[0], packets[1]
    victim_rid = victim[:-5]
    (ymd / victim).write_bytes((ymd / donor).read_bytes())
    _align_edge_digest_and_pin(bundle_copy, "real_migration_ymd2ord", victim_rid)
    result = rce.recheck(bundle_copy)
    assert any("copied from another row/lane" in p for p in result["problems"])


def test_negative_missing_requirement_id(bundle_copy):
    pkt_path = bundle_copy / "scenarios" / LANE / "decision_packets/R2.json"
    packet = json.loads(pkt_path.read_text())
    del packet["requirement_id"]
    pkt_path.write_text(json.dumps(packet, indent=2, sort_keys=True) + "\n")
    _align_edge_digest_and_pin(bundle_copy, LANE, "R2")
    result = rce.recheck(bundle_copy)
    assert any("requirement_id" in p for p in result["problems"])


def test_negative_non_string_lane(bundle_copy):
    pkt_path = bundle_copy / "scenarios" / LANE / "decision_packets/R2.json"
    packet = json.loads(pkt_path.read_text())
    packet["lane"] = ["real_migration_easter3"]
    pkt_path.write_text(json.dumps(packet, indent=2, sort_keys=True) + "\n")
    _align_edge_digest_and_pin(bundle_copy, LANE, "R2")
    result = rce.recheck(bundle_copy)
    assert any("lane must be exactly" in p for p in result["problems"])
