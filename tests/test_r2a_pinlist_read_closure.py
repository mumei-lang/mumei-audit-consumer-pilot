"""R2a CONSUMER_PINLIST family read-closure tests.

The generic consumer_pinlist_verify helper composes independent mechanisms:
whole-root pregate (hard-stop zero-read), pinlist read closure, strict
lexical entry validation, duplicate detection, file-set closedness, and
per-entry pin_read_problems before controlled reads. Tests here fix the
closure on representative validators and directly observe read counts via
monkeypatch — never inferring no-read from failure shape alone.
"""

import os
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import evidence_containment as ec
import validate_antecedent_correction_recheck as correction
import validate_antecedent_vacuity_recheck as vacuity
import validate_callee_precondition_recheck as callee
import validate_detector_batch_recheck as detector
import validate_lane_c_round2_recheck as round2
import validate_lane_c_round3_void_recheck as round3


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


def test_vacuity_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "antecedent-vacuity-recheck")
    problems, _result = vacuity.compute(repo)
    assert problems == [], problems


def test_callee_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "callee-precondition-recheck")
    problems, _result = callee.compute(repo)
    assert problems == [], problems


def test_round2_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "lane-c-round2-recheck")
    problems, _result = round2.compute(repo)
    assert problems == [], problems


# --------------------------------------------- c91a inventory repro (req 5)


def test_vacuity_byte_identical_outside_victim_never_passes(tmp_path):
    """requirement 5: the byte-identical outside victim symlink that passed
    before must now fail closed — structural containment, not digests."""
    repo = fake_repo(tmp_path, "antecedent-vacuity-recheck")
    base = repo / "evidence/antecedent-vacuity-recheck"
    victim = tmp_path / "victim"
    victim.write_bytes((base / "round1-armB.json").read_bytes())  # byte-identical
    os.remove(base / "round1-armB.json")
    os.symlink(victim, base / "round1-armB.json")
    with pytest.raises(ValueError, match="contamination|symlink"):
        vacuity.compute(repo)


def test_vacuity_victim_never_read(tmp_path, monkeypatch):
    repo = fake_repo(tmp_path, "antecedent-vacuity-recheck")
    base = repo / "evidence/antecedent-vacuity-recheck"
    victim = tmp_path / "victim"
    victim.write_bytes((base / "round1-armB.json").read_bytes())
    os.remove(base / "round1-armB.json")
    os.symlink(victim, base / "round1-armB.json")
    counter = ReadCounter(monkeypatch)
    with pytest.raises(ValueError):
        vacuity.compute(repo)
    assert counter.under(base) == [], "contaminated root must have zero reads"


# ------------------------------------------- hard-stop zero-read (req 4)


def test_zero_read_outer_round3(tmp_path, monkeypatch):
    repo = fake_repo(tmp_path, "lane-c-round3-void-recheck")
    outer = repo / "evidence/lane-c-round3-void-recheck"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, outer / "stray-link")
    counter = ReadCounter(monkeypatch)
    with pytest.raises(ValueError):
        round3.compute(repo)
    assert counter.under(outer) == []


def test_zero_read_nested_producer_tree_round2(tmp_path, monkeypatch):
    """round2 root binding: pinlist at tree root, producer/ subtree nested —
    a stray symlink anywhere in the tree (incl. nested producer) gates the
    whole tree before any byte read."""
    repo = fake_repo(tmp_path, "lane-c-round2-recheck")
    tree = repo / "evidence/lane-c-round2-recheck"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, tree / "producer/stray-nested-link")
    counter = ReadCounter(monkeypatch)
    with pytest.raises(ValueError):
        round2.compute(repo)
    assert counter.under(tree) == []


def test_nonvacuity_clean_tree_reads_many_bytes(tmp_path, monkeypatch):
    repo = fake_repo(tmp_path, "antecedent-vacuity-recheck")
    counter = ReadCounter(monkeypatch)
    vacuity.compute(repo)
    assert len(counter.under(repo / "evidence/antecedent-vacuity-recheck")) > 5


# ----------------------------------------------- pinlist closure


def test_pinlist_symlink_never_read(tmp_path):
    repo = fake_repo(tmp_path, "callee-precondition-recheck")
    base = repo / "evidence/callee-precondition-recheck"
    victim = tmp_path / "evil_pinlist"
    victim.write_bytes((base / "CONSUMER_PINLIST.sha256").read_bytes())
    os.remove(base / "CONSUMER_PINLIST.sha256")
    os.symlink(victim, base / "CONSUMER_PINLIST.sha256")
    with pytest.raises(ValueError):
        callee.compute(repo)


def test_pinlist_fifo_no_blocking(tmp_path):
    if not hasattr(os, "mkfifo"):
        pytest.skip("no mkfifo")
    repo = fake_repo(tmp_path, "callee-precondition-recheck")
    base = repo / "evidence/callee-precondition-recheck"
    os.remove(base / "CONSUMER_PINLIST.sha256")
    os.mkfifo(base / "CONSUMER_PINLIST.sha256")
    with pytest.raises(ValueError):
        callee.compute(repo)  # hangs forever if the pinlist read is attempted


# --------------------------------------------------- lexical carriers


@pytest.mark.parametrize(
    "carrier",
    ["../escape", "a/../../x", "/abs/path", "C:/drive", "back\\slash", "a/./b",
     "./lead", "a//b", "", "~tilde", "a/../b"],
    ids=str,
)
def test_pinlist_entry_carriers_rejected(tmp_path, carrier):
    repo = fake_repo(tmp_path, "callee-precondition-recheck")
    base = repo / "evidence/callee-precondition-recheck"
    pinlist = base / "CONSUMER_PINLIST.sha256"
    original = pinlist.read_text()
    first = original.splitlines()[0]
    parts = first.split(maxsplit=2)
    evil = f"{parts[0]} {parts[1]} {carrier}"
    pinlist.write_text(original.replace(first, evil, 1))
    problems, _r = callee.compute(repo)
    # empty carriers collapse the line shape (malformed) while non-empty
    # carriers hit the strict lexical closure — both are fail-closed rejection
    assert any("POSIX" in p or "not a confined" in p or "malformed" in p for p in problems), problems


def test_duplicate_entry_detected(tmp_path):
    repo = fake_repo(tmp_path, "callee-precondition-recheck")
    base = repo / "evidence/callee-precondition-recheck"
    pinlist = base / "CONSUMER_PINLIST.sha256"
    lines = pinlist.read_text().splitlines()
    pinlist.write_text("\n".join([lines[0], lines[0]] + lines[1:]) + "\n")
    problems, _r = callee.compute(repo)
    assert any("duplicate" in p for p in problems)


def test_fileset_drift_detected(tmp_path):
    repo = fake_repo(tmp_path, "callee-precondition-recheck")
    base = repo / "evidence/callee-precondition-recheck"
    (base / "undeclared.txt").write_text("stray")
    problems, _r = callee.compute(repo)
    assert any("file set mismatch" in p for p in problems)


def test_stray_fifo_gates_before_fileset_scan(tmp_path):
    if not hasattr(os, "mkfifo"):
        pytest.skip("no mkfifo")
    repo = fake_repo(tmp_path, "callee-precondition-recheck")
    base = repo / "evidence/callee-precondition-recheck"
    os.mkfifo(base / "stray-fifo")
    with pytest.raises(ValueError):
        callee.compute(repo)


def test_dangling_symlink_pin_entry(tmp_path):
    repo = fake_repo(tmp_path, "antecedent-vacuity-recheck")
    base = repo / "evidence/antecedent-vacuity-recheck"
    os.remove(base / "round1-armB.json")
    os.symlink(tmp_path / "nonexistent", base / "round1-armB.json")
    with pytest.raises(ValueError):
        vacuity.compute(repo)


def test_symlinked_parent_component(tmp_path):
    """vacuity pins are top-level in the root — nested-parent closure is
    exercised on round2 whose entries nest under producer/ subdirs: symlink
    the producer dir itself."""
    repo = fake_repo(tmp_path, "lane-c-round2-recheck")
    tree = repo / "evidence/lane-c-round2-recheck"
    outside = tmp_path / "outside_producer"
    shutil.move(str(tree / "producer"), str(outside))
    os.symlink(outside, tree / "producer")
    with pytest.raises(ValueError, match="symlink"):
        round2.compute(repo)


# ------------------------------------------------------- detector tar


def test_detector_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "detector-batch-recheck")
    problems, _result = detector.compute(repo)
    assert problems == [], problems


def test_detector_contamination_zero_read(tmp_path, monkeypatch):
    repo = fake_repo(tmp_path, "detector-batch-recheck")
    base = repo / "evidence/detector-batch-recheck"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, base / "stray-link")
    counter = ReadCounter(monkeypatch)
    with pytest.raises(ValueError):
        detector.compute(repo)
    assert counter.under(base) == []


# ------------------------------------------------ canonical nonvacuity


def test_strict_relpath_matrix():
    for bad in ["../x", "/abs", "C:/d", "a\\b", "a/./b", "", "~x", "a//b"]:
        assert ec.strict_relpath(bad) is None
    for good in ["a/b/c.json", "file.txt", "x/y-z_1.sha256"]:
        assert ec.strict_relpath(good) is not None


def test_naive_pinlist_parse_follows_symlink(tmp_path):
    """strict-vs-old nonvacuity: legacy-style direct read_text on a symlinked
    pinlist returns attacker-controlled bytes without any signal."""
    victim = tmp_path / "evil"
    victim.write_text("deadbeef 1 x.txt\n")
    link = tmp_path / "tree" / "CONSUMER_PINLIST.sha256"
    (tmp_path / "tree").mkdir()
    os.symlink(victim, link)
    legacy = link.read_text()
    assert "deadbeef" in legacy, "unguarded reads consume victim bytes"
    problems = []
    with pytest.raises(ValueError):
        ec.consumer_pinlist_verify(tmp_path / "tree", problems)


# ------------------------------------------- correction cross-tree closure


def _correction_repo(tmp_path):
    return fake_repo(tmp_path, "antecedent-correction-recheck", "antecedent-exclusion-recheck")


def test_correction_valid_passes(tmp_path):
    repo = _correction_repo(tmp_path)
    problems, _result = correction.compute(repo)
    assert problems == [], problems


def test_correction_cross_tree_victim_never_verified(tmp_path):
    """Blocking 1 regression: byte-identical outside victim symlink on the
    cross-tree exclusion baseline doc must never reach verification."""
    repo = _correction_repo(tmp_path)
    orig = repo / "evidence/antecedent-exclusion-recheck/antecedent-exclusion-lint-evaluation.json"
    victim = tmp_path / "victim.json"
    victim.write_bytes(orig.read_bytes())  # byte-identical
    os.remove(orig)
    os.symlink(victim, orig)
    with pytest.raises(ValueError, match="symlink|contamination"):
        correction.compute(repo)


def test_correction_cross_tree_contaminated_zero_read(tmp_path, monkeypatch):
    repo = _correction_repo(tmp_path)
    xtree = repo / "evidence/antecedent-exclusion-recheck"
    victim = tmp_path / "victim.json"
    victim.write_bytes(b"x")
    os.symlink(victim, xtree / "stray-link")
    counter = ReadCounter(monkeypatch)
    with pytest.raises(ValueError):
        correction.compute(repo)
    assert counter.under(xtree) == []


def test_correction_clean_cross_tree_nonvacuity(tmp_path, monkeypatch):
    repo = _correction_repo(tmp_path)
    counter = ReadCounter(monkeypatch)
    correction.compute(repo)
    assert len(counter.under(repo / "evidence/antecedent-exclusion-recheck")) >= 1


# ------------------------------------------------- drift addendum pin check


def test_addendum_current_pins_match_committed_bytes():
    """The drift addendum's current-script pins must match committed bytes —
    recomputed here so the document can never silently diverge again."""
    import hashlib

    doc = (ROOT / "docs/analysis/2026-12-12-r2a-consumer-pinlist-containment-script-drift.md").read_text()
    for script in ["validate_detector_batch_recheck.py", "validate_lane_c_round4_recheck.py"]:
        raw = (ROOT / "scripts" / script).read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        assert sha in doc, f"{script}: current sha256 {sha} not pinned in addendum"
        assert str(len(raw)) in doc, f"{script}: current byte count {len(raw)} not in addendum"
