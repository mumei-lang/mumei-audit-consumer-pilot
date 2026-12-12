"""R2b CONSUMER_PINLIST family read-closure tests — simple batch.

Same canonical mechanisms as R2a, fixed on the second batch of ten
validators: hard-stop zero-read pregate, pinlist read closure, strict
lexical/duplicate/file-set closedness, per-entry read closure, tar member
lexical validation, and the fa-correction cross-tree gate. The drift
addendum pins are recomputed from committed bytes so documentation can
never silently diverge.
"""

import hashlib
import os
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_encoding_risk_recheck as encoding
import validate_error_swallow_recheck as swallow
import validate_fa_correction_recheck as facorr
import validate_prompt_round2_recheck as prompt2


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


def test_encoding_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "encoding-risk-recheck")
    problems, _r = encoding.compute(repo)
    assert problems == [], problems


def test_swallow_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "error-swallow-recheck")
    problems, _r = swallow.compute(repo)
    assert problems == [], problems


def test_facorr_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "fa-correction-recheck", "prompt-strengthening-recheck")
    problems, _r = facorr.compute(repo)
    assert problems == [], problems


def test_prompt2_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "prompt-round2-recheck")
    problems, _r = prompt2.compute(repo)
    assert problems == [], problems


# ------------------------------------------- byte-identical victim regression


def test_encoding_byte_identical_outside_victim_never_passes(tmp_path):
    repo = fake_repo(tmp_path, "encoding-risk-recheck")
    base = repo / "evidence/encoding-risk-recheck"
    target = base / "ensures-encoding-replay.json"
    victim = tmp_path / "victim"
    victim.write_bytes(target.read_bytes())  # byte-identical
    os.remove(target)
    os.symlink(victim, target)
    with pytest.raises(ValueError, match="contamination|symlink"):
        encoding.compute(repo)


def test_victim_never_read(tmp_path, monkeypatch):
    repo = fake_repo(tmp_path, "encoding-risk-recheck")
    base = repo / "evidence/encoding-risk-recheck"
    target = base / "ensures-encoding-replay.json"
    victim = tmp_path / "victim"
    victim.write_bytes(target.read_bytes())
    os.remove(target)
    os.symlink(victim, target)
    counter = ReadCounter(monkeypatch)
    with pytest.raises(ValueError):
        encoding.compute(repo)
    assert counter.under(base) == []


# ------------------------------------------------------- hard-stop zero-read


def test_zero_read_stray_symlink_swallow(tmp_path, monkeypatch):
    repo = fake_repo(tmp_path, "error-swallow-recheck")
    base = repo / "evidence/error-swallow-recheck"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, base / "stray-link")
    counter = ReadCounter(monkeypatch)
    with pytest.raises(ValueError):
        swallow.compute(repo)
    assert counter.under(base) == []


def test_clean_tree_nonvacuity(tmp_path, monkeypatch):
    repo = fake_repo(tmp_path, "error-swallow-recheck")
    counter = ReadCounter(monkeypatch)
    swallow.compute(repo)
    # tar extraction reads via builtins.open (not Path.read_bytes), so the
    # pin-controlled reads visible here are the pinlist + pinned entries —
    # nonvacuous proof is that clean trees ARE read while contaminated are not
    assert len(counter.under(repo / "evidence/error-swallow-recheck")) >= 3


# ----------------------------------------------------------- pinlist closure


def test_pinlist_symlink_never_read(tmp_path):
    repo = fake_repo(tmp_path, "encoding-risk-recheck")
    base = repo / "evidence/encoding-risk-recheck"
    victim = tmp_path / "evil"
    victim.write_bytes((base / "CONSUMER_PINLIST.sha256").read_bytes())
    os.remove(base / "CONSUMER_PINLIST.sha256")
    os.symlink(victim, base / "CONSUMER_PINLIST.sha256")
    with pytest.raises(ValueError):
        encoding.compute(repo)


def test_pinlist_fifo_no_blocking(tmp_path):
    if not hasattr(os, "mkfifo"):
        pytest.skip("no mkfifo")
    repo = fake_repo(tmp_path, "encoding-risk-recheck")
    base = repo / "evidence/encoding-risk-recheck"
    os.remove(base / "CONSUMER_PINLIST.sha256")
    os.mkfifo(base / "CONSUMER_PINLIST.sha256")
    with pytest.raises(ValueError):
        encoding.compute(repo)


# ------------------------------------------------------------ entry closures


@pytest.mark.parametrize(
    "carrier",
    ["../escape", "a/../../x", "/abs/path", "C:/drive", "back\\slash", "a/./b",
     "./lead", "a//b", "~tilde"],
    ids=str,
)
def test_pinlist_entry_carriers_rejected(tmp_path, carrier):
    repo = fake_repo(tmp_path, "encoding-risk-recheck")
    base = repo / "evidence/encoding-risk-recheck"
    pinlist = base / "CONSUMER_PINLIST.sha256"
    original = pinlist.read_text()
    first = original.splitlines()[0]
    parts = first.split(maxsplit=2)
    pinlist.write_text(original.replace(first, f"{parts[0]} {parts[1]} {carrier}", 1))
    problems, _r = encoding.compute(repo)
    assert any("POSIX" in p or "not a confined" in p or "malformed" in p for p in problems), problems


def test_duplicate_entry_detected(tmp_path):
    repo = fake_repo(tmp_path, "encoding-risk-recheck")
    base = repo / "evidence/encoding-risk-recheck"
    pinlist = base / "CONSUMER_PINLIST.sha256"
    lines = pinlist.read_text().splitlines()
    pinlist.write_text("\n".join([lines[0], lines[0]] + lines[1:]) + "\n")
    problems, _r = encoding.compute(repo)
    assert any("duplicate" in p for p in problems)


def test_fileset_drift_detected(tmp_path):
    repo = fake_repo(tmp_path, "encoding-risk-recheck")
    base = repo / "evidence/encoding-risk-recheck"
    (base / "undeclared.txt").write_text("stray")
    problems, _r = encoding.compute(repo)
    assert any("file set mismatch" in p for p in problems)


def test_dangling_symlink_pin_entry(tmp_path):
    repo = fake_repo(tmp_path, "encoding-risk-recheck")
    base = repo / "evidence/encoding-risk-recheck"
    target = base / "ensures-encoding-replay.json"
    os.remove(target)
    os.symlink(tmp_path / "nonexistent", target)
    with pytest.raises(ValueError):
        encoding.compute(repo)


def test_symlinked_parent_component(tmp_path):
    repo = fake_repo(tmp_path, "prompt-round2-recheck")
    tree = repo / "evidence/prompt-round2-recheck"
    outside = tmp_path / "outside_producer"
    shutil.move(str(tree / "producer"), str(outside))
    os.symlink(outside, tree / "producer")
    with pytest.raises(ValueError, match="symlink"):
        prompt2.compute(repo)


# ------------------------------------------------------------- tar closure


def test_swallow_contamination_zero_read(tmp_path, monkeypatch):
    repo = fake_repo(tmp_path, "error-swallow-recheck")
    base = repo / "evidence/error-swallow-recheck"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, base / "stray")
    counter = ReadCounter(monkeypatch)
    with pytest.raises(ValueError):
        swallow.compute(repo)
    assert counter.under(base) == []


# ------------------------------------------- fa-correction cross-tree closure


def test_facorr_cross_tree_contaminated_zero_read(tmp_path, monkeypatch):
    repo = fake_repo(tmp_path, "fa-correction-recheck", "prompt-strengthening-recheck")
    xtree = repo / "evidence/prompt-strengthening-recheck"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, xtree / "stray-link")
    counter = ReadCounter(monkeypatch)
    with pytest.raises(ValueError, match="cross tree"):
        facorr.compute(repo)
    assert counter.under(xtree) == []


def test_facorr_cross_tree_victim_symlink_on_artifact(tmp_path):
    """byte-identical victim symlink on a cross-tree measurement artifact
    must gate before the digest comparison can pass."""
    repo = fake_repo(tmp_path, "fa-correction-recheck", "prompt-strengthening-recheck")
    art = repo / "evidence/prompt-strengthening-recheck/producer/multiround-replication/round1-armA.json"
    victim = tmp_path / "victim.json"
    victim.write_bytes(art.read_bytes())  # byte-identical
    os.remove(art)
    os.symlink(victim, art)
    with pytest.raises(ValueError, match="symlink|contamination"):
        facorr.compute(repo)


def test_facorr_clean_cross_tree_nonvacuity(tmp_path, monkeypatch):
    repo = fake_repo(tmp_path, "fa-correction-recheck", "prompt-strengthening-recheck")
    counter = ReadCounter(monkeypatch)
    facorr.compute(repo)
    assert len(counter.under(repo / "evidence/prompt-strengthening-recheck")) > 5


# ------------------------------------------------- drift addendum pin check


def test_addendum_current_pins_match_committed_bytes():
    doc = (ROOT / "docs/analysis/2026-12-12-r2b-consumer-pinlist-containment-script-drift.md").read_text()
    for script in [
        "validate_error_swallow_recheck.py",
        "validate_generic_class_base_recheck.py",
        "validate_go_loop_deferred_close_recheck.py",
        "validate_precondition_txorigin_recheck.py",
        "validate_prompt_round2_recheck.py",
    ]:
        raw = (ROOT / "scripts" / script).read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        assert sha in doc, f"{script}: current sha256 {sha} not pinned in addendum"
        assert str(len(raw)) in doc, f"{script}: current byte count {len(raw)} not in addendum"
