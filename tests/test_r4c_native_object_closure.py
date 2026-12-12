"""R4c native-object-acceptance nested fixed tree closure regressions.
tmp_path copies only; the committed evidence tree is never mutated.
mumei_bin=None + MUMEI_BIN unset throughout — the binary trust model is
out of scope and never exercised here."""
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import recheck_native_object_acceptance as rna

REPO = Path(__file__).resolve().parents[1]
SOURCE = REPO / "evidence/native-object-acceptance"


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


def tree_copy(tmp_path):
    root = tmp_path / "evidence"
    shutil.copytree(SOURCE, root)
    return root


def run(root):
    return rna.recheck(evidence_root=root, mumei_bin="/nonexistent-mumei-bin")


def test_clean_nonvacuity(tmp_path, monkeypatch):
    root = tree_copy(tmp_path)
    counter = ReadCounter(monkeypatch)
    report = run(root)
    # the pinned-binary boundary decides verified vs not_established (digest
    # mismatch/absence) — both are honest non-failure outcomes; the closure
    # requirement is that the lane is not failed and real reads happened
    assert report["overall"] in {"verified", "not_established"}
    assert len(counter.under(root)) > 3, "counter must observe real fixed-artifact reads"


def test_toplevel_fixed_symlink_victim_zero_read(tmp_path, monkeypatch):
    root = tree_copy(tmp_path)
    victim = tmp_path / "victim.json"
    victim.write_bytes((root / "acceptance.json").read_bytes())
    (root / "acceptance.json").unlink()
    (root / "acceptance.json").symlink_to(victim)
    counter = ReadCounter(monkeypatch)
    report = run(root)
    assert report["overall"] == "failed"
    assert counter.of(victim) == []
    assert victim.read_bytes() == (SOURCE / "acceptance.json").read_bytes()


def test_bundle_fixed_symlink_victim_zero_read(tmp_path, monkeypatch):
    root = tree_copy(tmp_path)
    victim = tmp_path / "victim.json"
    victim.write_bytes((root / "bundle/native-bundle.json").read_bytes())
    (root / "bundle/native-bundle.json").unlink()
    (root / "bundle/native-bundle.json").symlink_to(victim)
    counter = ReadCounter(monkeypatch)
    report = run(root)
    assert report["overall"] == "failed"
    assert counter.of(victim) == []


def test_bundle_program_o_symlink_victim_zero_read(tmp_path, monkeypatch):
    """program.o is not a direct digest target but is harness replay input —
    a symlinked carrier is contamination all the same, never read/used."""
    root = tree_copy(tmp_path)
    victim = tmp_path / "victim.o"
    victim.write_bytes(os.urandom(512))
    (root / "bundle/program.o").unlink()
    (root / "bundle/program.o").symlink_to(victim)
    counter = ReadCounter(monkeypatch)
    report = run(root)
    assert report["overall"] == "failed"
    assert counter.of(victim) == []
    assert len(victim.read_bytes()) == 512


def test_fixed_fifo_no_hang(tmp_path, monkeypatch):
    root = tree_copy(tmp_path)
    (root / "source.mm").unlink()
    os.mkfifo(root / "source.mm")
    counter = ReadCounter(monkeypatch)
    report = run(root)  # must return, never block
    assert report["overall"] == "failed"
    assert counter.under(root) == []


def test_bundle_fifo_no_hang(tmp_path, monkeypatch):
    root = tree_copy(tmp_path)
    os.mkfifo(root / "bundle/trap")
    counter = ReadCounter(monkeypatch)
    report = run(root)
    assert report["overall"] == "failed"
    assert counter.under(root) == []


def test_root_symlink_closure(tmp_path, monkeypatch):
    real = tree_copy(tmp_path)
    link = tmp_path / "linked"
    link.symlink_to(real)
    counter = ReadCounter(monkeypatch)
    report = run(link)
    assert report["overall"] == "failed"
    assert counter.under(real) == []


def test_ancestor_symlink_closure(tmp_path, monkeypatch):
    """Ancestor symlink within evidence scope: a symlinked `evidence` path
    component is contamination per the canonical scope rule — zero reads."""
    container = tmp_path / "container"
    container.mkdir()
    shutil.copytree(SOURCE, container / "native-object-acceptance")
    link = tmp_path / "evidence"
    link.symlink_to(container)
    counter = ReadCounter(monkeypatch)
    report = run(link / "native-object-acceptance")
    assert report["overall"] == "failed"
    assert counter.under(container / "native-object-acceptance") == []


def test_bundle_symlink_closure(tmp_path, monkeypatch):
    root = tree_copy(tmp_path)
    outside = tmp_path / "outside-bundle"
    shutil.copytree(root / "bundle", outside)
    shutil.rmtree(root / "bundle")
    (root / "bundle").symlink_to(outside)
    counter = ReadCounter(monkeypatch)
    report = run(root)
    assert report["overall"] == "failed"
    assert counter.under(outside) == []


def test_unknown_toplevel_regular_closed_set(tmp_path, monkeypatch):
    root = tree_copy(tmp_path)
    stray = root / "stray-notes.txt"
    stray.write_text("unknown but regular")
    counter = ReadCounter(monkeypatch)
    report = run(root)
    assert report["overall"] == "failed"
    assert any("closed-set violation" in p for p in report["problems"])
    assert counter.of(stray) == []


def test_unknown_bundle_regular_closed_set(tmp_path, monkeypatch):
    root = tree_copy(tmp_path)
    stray = root / "bundle/extra-object.o"
    stray.write_bytes(b"unknown bundle entry")
    counter = ReadCounter(monkeypatch)
    report = run(root)
    assert report["overall"] == "failed"
    assert any("closed-set violation" in p for p in report["problems"])
    assert counter.of(stray) == []


def test_stray_symlink_zero_read(tmp_path, monkeypatch):
    victim = tmp_path / "victim.bin"
    victim.write_bytes(b"stray victim")
    root = tree_copy(tmp_path)
    (root / "stray").symlink_to(victim)
    counter = ReadCounter(monkeypatch)
    report = run(root)
    assert report["overall"] == "failed"
    assert counter.of(victim) == []
    assert victim.read_bytes() == b"stray victim"


def test_required_absent_legacy_missing_evidence(tmp_path):
    """Required absence stays legacy missing_evidence — never contamination."""
    root = tree_copy(tmp_path)
    (root / "acceptance.json").unlink()
    report = run(root)
    assert report["overall"] == "missing_evidence"
    assert not any("closed-set violation" in p or "contamination" in p for p in report["problems"])


def test_bundle_record_absent_legacy_missing_evidence(tmp_path):
    root = tree_copy(tmp_path)
    (root / "bundle/native-bundle.json").unlink()
    report = run(root)
    assert report["overall"] == "missing_evidence"


def test_bundle_dir_absent_legacy_semantics(tmp_path):
    """bundle/ absent entirely: nested scan never fires, legacy missing path."""
    root = tree_copy(tmp_path)
    shutil.rmtree(root / "bundle")
    report = run(root)
    assert report["overall"] == "missing_evidence"


def test_root_absent_legacy_semantics(tmp_path):
    report = rna.recheck(evidence_root=tmp_path / "no-such-tree", mumei_bin=None)
    assert report["overall"] == "missing_evidence"


def test_sibling_contamination_no_effect(tmp_path):
    root = tree_copy(tmp_path)
    sibling = tmp_path / "unrelated"
    sibling.mkdir()
    victim = tmp_path / "victim.bin"
    victim.write_bytes(b"x")
    (sibling / "evil").symlink_to(victim)
    os.mkfifo(sibling / "fifo")
    report = run(root)
    assert report["overall"] != "failed"


def test_byte_exact_regression():
    """Baseline-vs-branch valid-output byte-exact pin on the committed tree.
    mumei_bin is pinned to a nonexistent path so the pinned-binary boundary
    is environment-independent (binary trust model out of scope) — the
    output is deterministic across machines."""
    out = json.dumps(rna.recheck(mumei_bin="/nonexistent-mumei-bin"), sort_keys=True).encode()
    assert len(out) == 1404
    assert hashlib.sha256(out).hexdigest() == "03e974008774eb9bbf43d8a28188d3238e569011d8e7f01ba83cf9fff50db8b4"
