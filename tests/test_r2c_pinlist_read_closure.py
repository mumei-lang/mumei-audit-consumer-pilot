"""R2c CONSUMER_PINLIST family read-closure tests — tar/archive-heavy batch.

Fixes the canonical closures on the third batch of fourteen validators plus
the new safe_tar_members lexical closure: strict relpath + duplicate member
detection before keying/extractfile, in-memory only. The drift addendum pins
are verified by parsing table rows as (script, sha256, bytes) triples.
"""

import hashlib
import io
import os
import re
import shutil
import sys
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import evidence_containment as ec  # noqa: E402
import validate_lean_unknown_taxonomy_recheck as unknown  # noqa: E402
import validate_receiver_alias_recheck as receiver  # noqa: E402
import validate_specimen1713_recheck as specimen  # noqa: E402
import validate_write_trace_recheck as wrtrace  # noqa: E402


def fake_repo(tmp_path, *evidence_dirs):
    repo = tmp_path / "repo"
    for d in evidence_dirs:
        src = ROOT / "evidence" / d
        dst = repo / "evidence" / d
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dst)
    return repo


class ReadCounter:
    def __init__(self, monkeypatch):
        self.calls = []
        orig_rb = Path.read_bytes
        orig_rt = Path.read_text
        calls = self.calls

        def spy_rb(self_path, *a, **k):
            calls.append(("read_bytes", str(self_path)))
            return orig_rb(self_path, *a, **k)

        def spy_rt(self_path, *a, **k):
            calls.append(("read_text", str(self_path)))
            return orig_rt(self_path, *a, **k)

        monkeypatch.setattr(Path, "read_bytes", spy_rb)
        monkeypatch.setattr(Path, "read_text", spy_rt)

    def under(self, root):
        root = str(root)
        return [c for c in self.calls if c[1].startswith(root)]


# ---------------------------------------------------------------- happy path


def test_receiver_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "receiver-alias-recheck")
    problems, _r = receiver.compute(repo)
    assert problems == [], problems


def test_specimen_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "specimen-1713-recheck")
    problems, _r = specimen.compute(repo)
    assert problems == [], problems


def test_unknown_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "lean-unknown-taxonomy-recheck", "lean-phase4-scan-recheck")
    problems, _r = unknown.compute(repo)
    assert problems == [], problems


# ------------------------------------------- victim / zero-read / nonvacuity


def test_receiver_byte_identical_victim_never_passes(tmp_path):
    repo = fake_repo(tmp_path, "receiver-alias-recheck")
    base = repo / "evidence/receiver-alias-recheck"
    target = base / "receiver-alias-remeasurement.tar.gz"
    victim = tmp_path / "victim"
    victim.write_bytes(target.read_bytes())  # byte-identical
    os.remove(target)
    os.symlink(victim, target)
    with pytest.raises(ValueError, match="contamination|symlink"):
        receiver.compute(repo)


def test_receiver_contamination_zero_read(tmp_path, monkeypatch):
    repo = fake_repo(tmp_path, "receiver-alias-recheck")
    base = repo / "evidence/receiver-alias-recheck"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, base / "stray")
    counter = ReadCounter(monkeypatch)
    with pytest.raises(ValueError):
        receiver.compute(repo)
    assert counter.under(base) == []


def test_receiver_clean_nonvacuity(tmp_path, monkeypatch):
    repo = fake_repo(tmp_path, "receiver-alias-recheck")
    counter = ReadCounter(monkeypatch)
    receiver.compute(repo)
    assert len(counter.under(repo / "evidence/receiver-alias-recheck")) >= 3


# ----------------------------------------------------------- pinlist closure


def test_pinlist_symlink_never_read(tmp_path):
    repo = fake_repo(tmp_path, "receiver-alias-recheck")
    base = repo / "evidence/receiver-alias-recheck"
    victim = tmp_path / "evil"
    victim.write_bytes((base / "CONSUMER_PINLIST.sha256").read_bytes())
    os.remove(base / "CONSUMER_PINLIST.sha256")
    os.symlink(victim, base / "CONSUMER_PINLIST.sha256")
    with pytest.raises(ValueError):
        receiver.compute(repo)


def test_pinlist_fifo_no_blocking(tmp_path):
    if not hasattr(os, "mkfifo"):
        pytest.skip("no mkfifo")
    repo = fake_repo(tmp_path, "receiver-alias-recheck")
    base = repo / "evidence/receiver-alias-recheck"
    os.remove(base / "CONSUMER_PINLIST.sha256")
    os.mkfifo(base / "CONSUMER_PINLIST.sha256")
    with pytest.raises(ValueError):
        receiver.compute(repo)


def test_duplicate_entry_detected(tmp_path):
    repo = fake_repo(tmp_path, "receiver-alias-recheck")
    base = repo / "evidence/receiver-alias-recheck"
    pinlist = base / "CONSUMER_PINLIST.sha256"
    lines = pinlist.read_text().splitlines()
    pinlist.write_text("\n".join([lines[0], lines[0]] + lines[1:]) + "\n")
    problems, _r = receiver.compute(repo)
    assert any("duplicate" in p for p in problems)


def test_fileset_drift_detected(tmp_path):
    repo = fake_repo(tmp_path, "receiver-alias-recheck")
    base = repo / "evidence/receiver-alias-recheck"
    (base / "undeclared.txt").write_text("stray")
    problems, _r = receiver.compute(repo)
    assert any("file set mismatch" in p for p in problems)


def test_dangling_symlink_pin_entry(tmp_path):
    repo = fake_repo(tmp_path, "receiver-alias-recheck")
    base = repo / "evidence/receiver-alias-recheck"
    target = base / "receiver-alias-remeasurement.tar.gz"
    os.remove(target)
    os.symlink(tmp_path / "nonexistent", target)
    with pytest.raises(ValueError):
        receiver.compute(repo)


def test_symlinked_parent_component(tmp_path):
    repo = fake_repo(tmp_path, "write-trace-recheck")
    tree = repo / "evidence/write-trace-recheck"
    outside = tmp_path / "outside"
    shutil.move(str(tree), str(outside))
    tree.parent.mkdir(parents=True, exist_ok=True)
    os.symlink(outside, tree)
    with pytest.raises(ValueError, match="symlink"):
        wrtrace.compute(repo)


# ------------------------------------------------- safe_tar_members closure


def _tar_bytes(members):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for name, data in members:
            ti = tarfile.TarInfo(name)
            ti.size = len(data)
            tf.addfile(ti, io.BytesIO(data))
    buf.seek(0)
    return buf


def test_safe_tar_members_valid_archive_nonvacuous():
    buf = _tar_bytes([("a/b.json", b"{}"), ("c.txt", b"x")])
    problems = []
    with tarfile.open(fileobj=buf, mode="r:gz") as tf:
        names = [m.name for m in ec.safe_tar_members(tf, problems)]
    assert names == ["a/b.json", "c.txt"]
    assert problems == []


@pytest.mark.parametrize(
    "bad", ["../escape", "/abs/path", "C:/drive", "back\\slash", "a/./b", "a//b", "./lead"], ids=str
)
def test_safe_tar_members_unsafe_carrier_rejected(bad):
    buf = _tar_bytes([(bad, b"x"), ("good.txt", b"y")])
    problems = []
    with tarfile.open(fileobj=buf, mode="r:gz") as tf:
        names = [m.name for m in ec.safe_tar_members(tf, problems)]
    assert names == ["good.txt"], "unsafe member never keyed"
    assert any("POSIX" in p or "not a confined" in p for p in problems)


def test_safe_tar_members_duplicate_rejected():
    buf = _tar_bytes([("dup.txt", b"first"), ("dup.txt", b"second")])
    problems = []
    seen = []
    with tarfile.open(fileobj=buf, mode="r:gz") as tf:
        for m in ec.safe_tar_members(tf, problems):
            seen.append((m.name, tf.extractfile(m).read()))
    # first occurrence keys, second never silently overwrites
    assert seen == [("dup.txt", b"first")]
    assert any("duplicate" in p for p in problems)


def test_safe_tar_members_reject_before_extractfile_ordering():
    """closure fires at iteration time — the unsafe member is never yielded,
    so no caller can extractfile it even by accident of ordering."""
    buf = _tar_bytes([("../evil", b"x"), ("ok", b"y")])
    problems = []
    extracted = []
    with tarfile.open(fileobj=buf, mode="r:gz") as tf:
        for m in ec.safe_tar_members(tf, problems):
            extracted.append(m.name)
            tf.extractfile(m).read()
    assert extracted == ["ok"]


# --------------------------------------------- cross-tree (lean-unknown)


def test_unknown_cross_tree_contaminated_zero_read(tmp_path, monkeypatch):
    repo = fake_repo(tmp_path, "lean-unknown-taxonomy-recheck", "lean-phase4-scan-recheck")
    xtree = repo / "evidence/lean-phase4-scan-recheck"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, xtree / "stray")
    counter = ReadCounter(monkeypatch)
    with pytest.raises(ValueError, match="cross tree"):
        unknown.compute(repo)
    assert counter.under(xtree) == []


def test_unknown_cross_tree_scan_victim_symlink(tmp_path):
    repo = fake_repo(tmp_path, "lean-unknown-taxonomy-recheck", "lean-phase4-scan-recheck")
    scan = repo / "evidence/lean-phase4-scan-recheck/phase4-std-scan.tar.gz"
    victim = tmp_path / "victim.tar.gz"
    victim.write_bytes(scan.read_bytes())  # byte-identical
    os.remove(scan)
    os.symlink(victim, scan)
    with pytest.raises(ValueError, match="symlink|contamination"):
        unknown.compute(repo)


def test_unknown_clean_cross_tree_nonvacuity(tmp_path, monkeypatch):
    repo = fake_repo(tmp_path, "lean-unknown-taxonomy-recheck", "lean-phase4-scan-recheck")
    counter = ReadCounter(monkeypatch)
    unknown.compute(repo)
    # the archive itself is read via tarfile.open (builtins.open), but the
    # tree scan reads nothing — nonvacuity is proven by successful compute
    # plus outer-tree pinlist reads being counted
    assert len(counter.under(repo / "evidence/lean-unknown-taxonomy-recheck")) >= 3


# -------------------------------------- drift addendum pin check (strong)


def test_addendum_current_pins_match_committed_bytes():
    """Table-row-parse form: each pinned script must appear with its current
    sha256 AND byte count as a matching triple in the digest-pin table —
    substring presence of a sha alone is not sufficient."""
    doc = (ROOT / "docs/analysis/2026-12-12-r2c-consumer-pinlist-containment-script-drift.md").read_text()
    rows = re.findall(r"\| `scripts/([a-z0-9_]+\.py)` \(current\) \| `([0-9a-f]{64})` \| (\d+) \|", doc)
    assert len(rows) == 4, f"expected 4 current-pin rows, got {len(rows)}"
    table = {name: (sha, int(n)) for name, sha, n in rows}
    for script in [
        "validate_resource_lifecycle_recheck.py",
        "validate_sequence_subclass_recheck.py",
        "validate_solidity_division_recheck.py",
        "validate_specimen1713_recheck.py",
    ]:
        assert script in table, f"{script} missing from digest-pin table"
        raw = (ROOT / "scripts" / script).read_bytes()
        want = (hashlib.sha256(raw).hexdigest(), len(raw))
        assert table[script] == want, f"{script}: table triple {table[script]} != committed {want}"


def test_addendum_narrative_rows_match_too():
    """the narrative drift table carries the same current triple."""
    doc = (ROOT / "docs/analysis/2026-12-12-r2c-consumer-pinlist-containment-script-drift.md").read_text()
    rows = re.findall(r"\| `scripts/([a-z0-9_]+\.py)` \| `[0-9a-f]{64}` \| \d+ \| `([0-9a-f]{64})` \| (\d+) \|", doc)
    assert len(rows) == 4
    for name, sha, n in rows:
        raw = (ROOT / "scripts" / name).read_bytes()
        assert (sha, int(n)) == (hashlib.sha256(raw).hexdigest(), len(raw))
