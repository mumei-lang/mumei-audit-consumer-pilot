"""R4a fixed-name flat pack closure regressions — payment-ledger / ymd2ord
eager Pack read boundary. tmp_path copies only; committed packs never mutated."""
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import recheck_payment_ledger_pack as rp
import recheck_ymd2ord_pack as ry

REPO = Path(__file__).resolve().parents[1]


class ReadCounter:
    def __init__(self, monkeypatch):
        self.reads = []
        orig_bytes = Path.read_bytes
        orig_text = Path.read_text
        def cb(path, *a, **k):
            self.reads.append(str(path))
            return orig_bytes(path, *a, **k)
        def ct(path, *a, **k):
            self.reads.append(str(path))
            return orig_text(path, *a, **k)
        monkeypatch.setattr(Path, "read_bytes", cb)
        monkeypatch.setattr(Path, "read_text", ct)

    def of(self, victim):
        needle = os.path.realpath(victim)
        return [r for r in self.reads if os.path.realpath(r) == needle]

    def under(self, root):
        return [r for r in self.reads if str(r).startswith(str(root) + "/")]


LANES = [
    ("payment-ledger-pack", lambda root: rp.recheck(root)),
    ("ymd2ord-pack", lambda root: ry.recheck(root, None)),
]


def pack_copy(tmp_path, lane):
    root = tmp_path / "pack"
    shutil.copytree(REPO / "evidence" / lane, root)
    return root


import pytest


@pytest.mark.parametrize("lane,run", LANES)
def test_clean_nonvacuity(tmp_path, monkeypatch, lane, run):
    root = pack_copy(tmp_path, lane)
    counter = ReadCounter(monkeypatch)
    report = run(root)
    assert report["ok"] is True
    assert len(counter.under(root)) > 3, "counter must observe real fixed-artifact reads"


@pytest.mark.parametrize("lane,run", LANES)
def test_stray_symlink_victim_zero_read(tmp_path, monkeypatch, lane, run):
    victim = tmp_path / "victim.bin"
    victim.write_bytes(b"stray victim bytes")
    root = pack_copy(tmp_path, lane)
    (root / "stray.json").symlink_to(victim)
    counter = ReadCounter(monkeypatch)
    report = run(root)
    assert report["ok"] is False
    assert counter.of(victim) == []
    assert victim.read_bytes() == b"stray victim bytes"


@pytest.mark.parametrize("lane,run", LANES)
def test_fixed_artifact_symlink_byte_identical_victim_no_pass(tmp_path, monkeypatch, lane, run):
    """Byte-identical outside victim at a fixed artifact carrier: even though
    the bytes match the honest artifact exactly, the symlinked carrier is
    contamination — zero reads, no pass."""
    root = pack_copy(tmp_path, lane)
    victim = tmp_path / "victim.json"
    victim.write_bytes((root / "requirements.json").read_bytes())
    (root / "requirements.json").unlink()
    (root / "requirements.json").symlink_to(victim)
    counter = ReadCounter(monkeypatch)
    report = run(root)
    assert report["ok"] is False
    assert counter.of(victim) == []


@pytest.mark.parametrize("lane,run", LANES)
def test_stray_fifo_no_hang(tmp_path, monkeypatch, lane, run):
    root = pack_copy(tmp_path, lane)
    os.mkfifo(root / "trap-fifo")
    counter = ReadCounter(monkeypatch)
    report = run(root)  # must return, never block on the FIFO
    assert report["ok"] is False
    assert counter.under(root) == []


@pytest.mark.parametrize("lane,run", LANES)
def test_unknown_regular_file_closed_set_violation(tmp_path, monkeypatch, lane, run):
    root = pack_copy(tmp_path, lane)
    (root / "stray-notes.txt").write_text("honest-looking but unknown")
    counter = ReadCounter(monkeypatch)
    report = run(root)
    assert report["ok"] is False
    detail = report["checks"][0]["detail"]
    assert "closed-set violation" in detail
    assert counter.of(root / "stray-notes.txt") == []


@pytest.mark.parametrize("lane,run", LANES)
def test_unknown_subdirectory_closed_set_violation(tmp_path, lane, run):
    root = pack_copy(tmp_path, lane)
    (root / "nested").mkdir()
    (root / "nested/anything.json").write_text("{}")
    report = run(root)
    assert report["ok"] is False


@pytest.mark.parametrize("lane,run", LANES)
def test_root_symlink_closure(tmp_path, monkeypatch, lane, run):
    real = pack_copy(tmp_path, lane)
    link = tmp_path / "linked-pack"
    link.symlink_to(real)
    counter = ReadCounter(monkeypatch)
    report = run(link)
    assert report["ok"] is False
    assert counter.under(real) == []


@pytest.mark.parametrize("lane,run", LANES)
def test_required_absent_semantics_preserved(tmp_path, lane, run):
    """Required artifact absence is ordinary absent evidence — legacy missing
    semantics, never a contamination hard-stop with zero checks."""
    root = pack_copy(tmp_path, lane)
    (root / "requirements.json").unlink()
    report = run(root)
    assert report["ok"] is False
    assert len(report["checks"]) > 1, "absent evidence must degrade per-check, not hard-stop"
    assert report["checks"][0]["name"] != "evidence_containment"


@pytest.mark.parametrize("lane,run", LANES)
def test_pack_root_absent_semantics_preserved(tmp_path, lane, run):
    missing = tmp_path / "no-such-pack"
    report = run(missing)
    assert report["ok"] is False
    assert report["checks"][0]["name"] != "evidence_containment"


def test_ymd_optional_additive_absent_semantics_preserved(tmp_path):
    """ymd optional additive artifact absence stays legacy non-error/degraded:
    removing spec-validation artifacts yields the backward-compatible
    not_established, never a containment failure."""
    root = pack_copy(tmp_path, "ymd2ord-pack")
    (root / "spec_validation_before_epoch_refinement.json").unlink()
    (root / "spec_validation_after_epoch_refinement.json").unlink()
    report = ry.recheck(root, None)
    names = {c["name"] for c in report["checks"]}
    assert "evidence_containment" not in names
    boundary = next(c for c in report["checks"] if c["name"] == "spec_validation_boundary")
    assert boundary["status"] == "not_established"
    assert "legacy" in boundary["detail"]


def test_ymd_optional_additive_present_still_read(tmp_path):
    """Additive agent-spec-quality.json is inside the closed set — when
    present it is read and validated exactly as before."""
    root = pack_copy(tmp_path, "ymd2ord-pack")
    # an optional additive basename inside the closed set — even malformed
    # content must reach the lane's own check, never a containment hard-stop
    (root / "agent-spec-quality.json").write_text("{broken json")
    report = ry.recheck(root, None)
    names = {c["name"] for c in report["checks"]}
    assert "evidence_containment" not in names
    assert "agent_spec_quality_boundary" in names


@pytest.mark.parametrize("lane,run", LANES)
def test_sibling_contamination_does_not_affect_lane(tmp_path, lane, run):
    """Independent-tree isolation: contamination in an unrelated sibling
    directory never gates this lane's bundle root."""
    root = pack_copy(tmp_path, lane)
    sibling = tmp_path / "unrelated"
    sibling.mkdir()
    victim = tmp_path / "victim.bin"
    victim.write_bytes(b"x")
    (sibling / "evil").symlink_to(victim)
    os.mkfifo(sibling / "fifo")
    report = run(root)
    assert report["ok"] is True


def test_byte_exact_regression():
    """Baseline-vs-branch valid-output byte-exact pin: concatenated canonical
    recheck reports of both lanes on committed packs."""
    out = json.dumps(rp.recheck(REPO / "evidence/payment-ledger-pack"), sort_keys=True).encode()
    out += json.dumps(ry.recheck(REPO / "evidence/ymd2ord-pack", None), sort_keys=True).encode()
    assert len(out) == 14925
    assert hashlib.sha256(out).hexdigest() == "2b2b480fa010f693b419b33a648414534e32eaf87fd08eb0d35de3f3e8efe6c7"
