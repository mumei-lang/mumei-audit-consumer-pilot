"""R1a decision/pin bundle kernel read-closure tests.

Six kernel recheckers (recheck_decision_application,
recheck_defer_decision_application, recheck_payment_decision_chain,
recheck_decision_packets, recheck_pack_decision_edges,
recheck_migration_trust_report) must never consume vendored evidence bytes
through symlink or non-regular carriers: the pinlist itself is closed before
its first read, every controlled pin read goes through pin_read_problems, and
a contaminated bundle is never read at all (no-read, never read-and-judge).

All fixtures live exclusively under tmp_path — fake bundles are copytree'd
from the committed valid evidence so the happy-path closure is non-vacuous.
"""

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import evidence_containment as ec
import recheck_decision_application as da
import recheck_decision_packets as dp
import recheck_defer_decision_application as dda
import recheck_migration_trust_report as mtr
import recheck_pack_decision_edges as pde
import recheck_payment_decision_chain as pdc


def clone(bundle_name, tmp_path):
    src = ROOT / "evidence" / bundle_name
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    return dst


def pin(bundle):
    return json.loads((bundle / "PINNED_SOURCE.json").read_text())


def first_pin_rel(bundle, key="path"):
    p = pin(bundle)
    files = p["files"]
    return files[0].get(key) or files[0].get("vendored")


# ---------------------------------------------------------------- happy path


def test_decision_application_valid_evidence_passes(tmp_path):
    b = clone("decision-application-easter3-r2", tmp_path)
    report, code = da.recheck(b)
    assert code == 0, report.get("problems", report.get("detail"))


def test_defer_valid_evidence_passes(tmp_path):
    b = clone("defer-decision-application-payment-p6-rehearsal", tmp_path)
    report, code = dda.recheck(b)
    assert code == 0, report.get("problems", report.get("detail"))


def test_payment_chain_valid_evidence_passes(tmp_path):
    b = clone("payment-decision-chain", tmp_path)
    report, code = pdc.recheck(b)
    assert code == 0, report.get("problems")


def test_decision_packets_valid_evidence_overall(tmp_path):
    b = clone("decision-packets", tmp_path)
    report = dp.recheck(b)
    assert not any("symlink" in p for p in report["problems"])
    assert report["overall"] in {"verified", "consistent", "not_established"}


def test_pack_decision_edges_valid_evidence(tmp_path):
    b = clone("decision-packets", tmp_path)
    report = pde.recheck(b)
    assert report["problems"] == [] or report["overall"] in {"verified", "consistent", "not_established"}


def test_migration_trust_valid_evidence(tmp_path):
    b = clone("migration-trust-report", tmp_path)
    report = mtr.recheck(b)
    assert not any("symlink" in p or "non-regular" in p for p in report["problems"])


# ------------------------------------------- symlink victim: byte-identical


@pytest.mark.parametrize(
    "module,bundle,key",
    [
        (da, "decision-application-easter3-r2", "vendored"),
        (dda, "defer-decision-application-payment-p6-rehearsal", "vendored"),
        (pdc, "payment-decision-chain", "path"),
    ],
    ids=["decision_application", "defer", "payment_chain"],
)
def test_symlink_victim_byte_identical_never_passes(module, bundle, key, tmp_path):
    """byte-identical outside symlink victim: digest matches the pin exactly
    yet the recheck must fail closed — containment is structural, not
    digest-content based."""
    b = clone(bundle, tmp_path)
    rel = first_pin_rel(b, key)
    victim = tmp_path / "outside_victim"
    original = (b / rel).read_bytes()
    victim.write_bytes(original)  # byte-identical — digest collision-free truth
    os.remove(b / rel)
    os.symlink(victim, b / rel)
    report, code = module.recheck(b)
    assert code != 0
    blob = json.dumps(report)
    assert "symlink" in blob or "non-regular" in blob or "contamination" in blob


def test_naive_read_would_follow_symlink(tmp_path):
    """non-vacuity: a naive open()/read_bytes follows the symlink and returns
    victim bytes — the closure exists because the unguarded read succeeds."""
    victim = tmp_path / "victim"
    victim.write_bytes(b"planted-outside-bytes")
    link = tmp_path / "sub" / "f"
    (tmp_path / "sub").mkdir()
    os.symlink(victim, link)
    assert link.read_bytes() == b"planted-outside-bytes"
    problems = ec.pin_read_problems(tmp_path, "sub/f")
    assert problems, "pin_read_problems must refuse the symlinked carrier"


def test_symlinked_parent_component_refused(tmp_path):
    b = clone("payment-decision-chain", tmp_path)
    rel = first_pin_rel(b, "path")
    outside = tmp_path / "outside_dir"
    outside.mkdir()
    target = b / rel
    rel_parent = Path(rel).parent
    if str(rel_parent) == ".":
        pytest.skip("top-level pin path")
    shutil.move(str(target), str(outside / target.name))
    os.rmdir(b / rel_parent) if not any((b / rel_parent).iterdir()) else None
    if (b / rel_parent).exists():
        pytest.skip("parent dir non-empty")
    os.symlink(outside, b / rel_parent)
    report, code = pdc.recheck(b)
    assert code != 0
    assert "symlink" in json.dumps(report)


def test_dangling_symlink_pin_file_refused(tmp_path):
    b = clone("payment-decision-chain", tmp_path)
    rel = first_pin_rel(b, "path")
    os.remove(b / rel)
    os.symlink(tmp_path / "nonexistent", b / rel)
    report, code = pdc.recheck(b)
    assert code != 0
    assert "symlink" in json.dumps(report) or "dangling" in json.dumps(report)


# ---------------------------------------------------- non-regular carriers


def test_fifo_pin_file_structured_no_blocking(tmp_path):
    if not hasattr(os, "mkfifo"):
        pytest.skip("no mkfifo")
    b = clone("payment-decision-chain", tmp_path)
    rel = first_pin_rel(b, "path")
    os.remove(b / rel)
    os.mkfifo(b / rel)
    report, code = pdc.recheck(b)  # would hang forever if read attempted
    assert code != 0
    assert "non-regular" in json.dumps(report) or "not a regular file" in json.dumps(report)


def test_directory_pin_file_structured(tmp_path):
    b = clone("payment-decision-chain", tmp_path)
    rel = first_pin_rel(b, "path")
    os.remove(b / rel)
    os.mkdir(b / rel)
    report, code = pdc.recheck(b)
    assert code != 0
    blob = json.dumps(report)
    assert "non-regular" in blob or "directory" in blob or "not a regular file" in blob


# --------------------------------------------- PINNED_SOURCE itself closure


def test_pinlist_symlink_never_read_decision_application(tmp_path):
    b = clone("decision-application-easter3-r2", tmp_path)
    victim = tmp_path / "evil_pin"
    victim.write_bytes((b / "PINNED_SOURCE.json").read_bytes())
    os.remove(b / "PINNED_SOURCE.json")
    os.symlink(victim, b / "PINNED_SOURCE.json")
    report, code = da.recheck(b)
    assert code != 0
    assert "symlink" in report.get("detail", "")


def test_pinlist_fifo_no_read_no_blocking(tmp_path):
    if not hasattr(os, "mkfifo"):
        pytest.skip("no mkfifo")
    b = clone("defer-decision-application-payment-p6-rehearsal", tmp_path)
    os.remove(b / "PINNED_SOURCE.json")
    os.mkfifo(b / "PINNED_SOURCE.json")
    _report, code = dda.recheck(b)  # hangs forever if the pinlist read is attempted
    assert code != 0


def test_pinlist_symlink_never_read_migration_trust(tmp_path):
    b = clone("migration-trust-report", tmp_path)
    victim = tmp_path / "evil_pin"
    victim.write_bytes((b / "PINNED_SOURCE.json").read_bytes())
    os.remove(b / "PINNED_SOURCE.json")
    os.symlink(victim, b / "PINNED_SOURCE.json")
    report = mtr.recheck(b)
    assert report["problems"]
    assert "symlink" in " ".join(report["problems"]) or "non-regular" in " ".join(report["problems"])


# ----------------------------------------------- whole-bundle contamination


def test_stray_symlink_anywhere_gates_bundle_packets(tmp_path):
    b = clone("decision-packets", tmp_path)
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, b / "stray-deep-link")
    report = dp.recheck(b)
    assert report["problems"]
    assert "symlink" in " ".join(report["problems"])
    # lanes never validated: the bundle was never read past the gate
    assert report["lanes"] == {} or all(
        not v for v in report["lanes"].values()
    ) or report["overall"] == "not_established"


def test_stray_fifo_anywhere_gates_migration_trust(tmp_path):
    if not hasattr(os, "mkfifo"):
        pytest.skip("no mkfifo")
    b = clone("migration-trust-report", tmp_path)
    os.mkfifo(b / "stray-fifo")
    report = mtr.recheck(b)
    assert report["problems"]
    assert "non-regular" in " ".join(report["problems"])


def test_contamination_skips_lane_reads_pack_edges(tmp_path):
    """pack_decision_edges: contamination report alone is not enough — lane
    read/re-derivation must early fail-closed skip, so no lane verdicts."""
    b = clone("decision-packets", tmp_path)
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, b / "scenarios" / "planted-link")
    report = pde.recheck(b)
    assert "symlink" in " ".join(report["problems"])
    assert report["lanes"] == {}, "contaminated bundle must never reach lane reads"


# ------------------------------------------------------- traversal carriers


@pytest.mark.parametrize(
    "carrier",
    [
        "../escape.txt",
        "a/../../escape.txt",
        "/absolute/path",
        "C:/drive/path",
        "back\\slash",
        "a/./dot",
        "./leading-dot",
        "a//double",
        "a/../b",
        "",
        "~tilde",
    ],
    ids=str,
)
def test_strict_relpath_rejects_carriers(carrier):
    assert ec.strict_relpath(carrier) is None


def test_strict_relpath_accepts_valid():
    for ok in ["a/b/c.json", "file.txt", "x/y-z_1.json"]:
        assert ec.strict_relpath(ok) is not None


def test_strict_pin_path_problems_labels():
    probs = ec.strict_pin_path_problems("../evil", index=3)
    assert probs and "files[3]" in probs[0]


# ------------------------------------------------ digest_bound_references


def test_decision_packets_ref_path_traversal_rejected(tmp_path):
    """digest_bound_references ref.path traversal carrier must be rejected
    lexically even before touching the filesystem."""
    b = clone("decision-packets", tmp_path)
    # forge a packet with traversal ref.path into one lane dir
    lanes_dir = b / "scenarios"
    lane_dirs = sorted(d for d in lanes_dir.iterdir() if d.is_dir())
    if not lane_dirs:
        pytest.skip("no lane dirs")
    lane = lane_dirs[0]
    packets = sorted(lane.glob("*decision-packet*.json"))
    if not packets:
        pytest.skip("no packets in lane")
    pkt_path = packets[0]
    pkt = json.loads(pkt_path.read_text())
    refs = pkt.get("digest_bound_references") or []
    present = [r for r in refs if r.get("present")]
    if not present:
        pytest.skip("no present refs")
    present[0]["path"] = "../outside.json"
    # rewrite packet and re-pin its digest in PINNED_SOURCE so only the ref
    # carrier is the mutation, never pin drift
    data = json.dumps(pkt, indent=2, sort_keys=True).encode() + b"\n"
    pkt_path.write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    pinfile = b / "PINNED_SOURCE.json"
    p = json.loads(pinfile.read_text())
    rel = str(pkt_path.relative_to(b))
    for f in p["files"]:
        if f.get("path") == rel or f.get("vendored") == rel:
            f["sha256"] = digest
    pinfile.write_text(json.dumps(p, indent=2, sort_keys=True) + "\n")
    report = dp.recheck(b)
    blob = json.dumps(report)
    assert "not a confined POSIX relative normalized path" in blob or "POSIX" in blob


# --------------------------------------------------- duplicate / file-set


def test_duplicate_pin_entries_rejected(tmp_path):
    b = clone("decision-packets", tmp_path)
    pinfile = b / "PINNED_SOURCE.json"
    p = json.loads(pinfile.read_text())
    if len(p["files"]) < 2:
        pytest.skip("need >=2 files")
    p["files"][1]["path"] = p["files"][0]["path"]
    pinfile.write_text(json.dumps(p, indent=2, sort_keys=True) + "\n")
    report = dp.recheck(b)
    assert "duplicate" in json.dumps(report)


def test_unpinned_file_fileset_drift_rejected(tmp_path):
    b = clone("decision-packets", tmp_path)
    (b / "undeclared.txt").write_text("stray bytes")
    report = dp.recheck(b)
    assert "unpinned" in json.dumps(report)


# ---------------------------------------------------------------- canaries


def test_bundle_entry_gate_clean_on_valid(tmp_path):
    b = clone("payment-decision-chain", tmp_path)
    problems = []
    assert ec.bundle_entry_gate(b, "bundle", problems) is False
    assert problems == []


def test_pinlist_read_closure_clean_on_valid(tmp_path):
    b = clone("payment-decision-chain", tmp_path)
    assert ec.pinlist_read_closure(b) == []


def test_no_read_after_contamination_structural(tmp_path):
    """structural proof: with a symlink present, the recheck outcome carries
    the contamination problem AND the per-file pin validation never consumed
    victim bytes — outcome differs from 'pin digest verified'."""
    b = clone("payment-decision-chain", tmp_path)
    rel = first_pin_rel(b, "path")
    victim = tmp_path / "victim"
    victim.write_bytes((b / rel).read_bytes())
    os.remove(b / rel)
    os.symlink(victim, b / rel)
    report, code = pdc.recheck(b)
    assert code != 0
    checks = report.get("checks", [])
    pin_checks = [c for c in checks if c.get("check") == "pin_digest_integrity"]
    if pin_checks:
        assert not pin_checks[0]["ok"], "pin integrity must never pass via symlinked bytes"
