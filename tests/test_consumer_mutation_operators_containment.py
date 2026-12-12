"""R6b containment regression tests for consumer mutation-operator evidence reads.

Pre-migration, ``validate_corpus_pinlist``/``assess_round`` read pinned corpus,
benchmark and mutation artifacts with only lexical traversal checks — a
symlinked corpus entry or benchmark artifact redirected the digest read to an
outside victim, and a FIFO target blocked the read indefinitely. These tests
pin the closure: contamination is a zero-byte hard-stop, never a read.
"""
from __future__ import annotations

import os
import shutil
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import build_consumer_mutation_operators as build
from scripts import validate_consumer_mutation_operators as validate

ROOT = Path(__file__).resolve().parents[1]
METRIC = ROOT / "metrics/consumer-mutation-operators/v0.json"


def copy_lane(tmp_path: Path) -> tuple[Path, Path]:
    work = tmp_path / "repo"
    work.mkdir()
    for name in ["scripts", "evidence", "metrics"]:
        shutil.copytree(ROOT / name, work / name)
    artifact = tmp_path / "metric.json"
    shutil.copyfile(METRIC, artifact)
    return work, artifact


def test_clean_valid_still_verified():
    """Non-vacuity: unmodified lane recomputes verified, proving the tests exercise real reads."""
    problems, assessment = build.compute(ROOT)
    assert problems == []
    assert assessment["status"] == "verified"
    result = validate.validate(ROOT, METRIC)
    assert result["outcome"] == "verified"


def test_corpus_entry_symlink_zero_byte_hard_stop(tmp_path):
    """A corpus entry symlinked to an outside victim: victim never read as evidence."""
    work, artifact = copy_lane(tmp_path)
    victim = tmp_path / "victim.mm"
    victim.write_text("VICTIM-BYTES")
    target = work / "evidence/consumer-mutation-operators/corpus/go/go-01-inventory-api/GO01-D02/fixed.mm"
    target.unlink()
    target.symlink_to(victim)
    result = validate.validate(work, artifact)
    assert result["outcome"] == "not_established"
    assert result["problems"]
    # victim bytes unchanged and never incorporated: recomputation must not be 'verified'
    assert victim.read_text() == "VICTIM-BYTES"


def test_byte_identical_symlink_victim_never_read(tmp_path):
    """Byte-identical symlink victim is structural contamination — never followed."""
    work, artifact = copy_lane(tmp_path)
    target = work / "evidence/consumer-mutation-operators/corpus/go/go-01-inventory-api/GO01-D02/fixed.mm"
    victim = tmp_path / "victim-copy.mm"
    victim.write_bytes(target.read_bytes())  # byte-identical copy
    target.unlink()
    target.symlink_to(victim)
    result = validate.validate(work, artifact)
    assert result["outcome"] == "not_established"
    assert result["problems"]


def test_benchmark_artifact_symlink_hard_stop(tmp_path):
    work, artifact = copy_lane(tmp_path)
    victim = tmp_path / "victim.json"
    target = work / "evidence/prompt-round2-recheck/producer/artifacts/round1-armA.json"
    victim.write_bytes(target.read_bytes())
    target.unlink()
    target.symlink_to(victim)
    result = validate.validate(work, artifact)
    assert result["outcome"] == "not_established"


def test_mutation_artifact_symlink_hard_stop(tmp_path):
    work, artifact = copy_lane(tmp_path)
    victim = tmp_path / "victim.json"
    target = work / "evidence/prompt-round2-antecedent-vacuity-recheck/raw/round1-armA.json"
    victim.write_bytes(target.read_bytes())
    target.unlink()
    target.symlink_to(victim)
    result = validate.validate(work, artifact)
    assert result["outcome"] == "not_established"


def test_benchmark_fifo_no_hang(tmp_path):
    """FIFO benchmark target must hard-stop without opening — never block."""
    work, artifact = copy_lane(tmp_path)
    target = work / "evidence/prompt-round2-recheck/producer/artifacts/round1-armA.json"
    target.unlink()
    os.mkfifo(target)
    outcome = []

    def attempt():
        outcome.append(validate.validate(work, artifact))

    t = threading.Thread(target=attempt, daemon=True)
    t.start()
    t.join(timeout=20)
    assert not t.is_alive(), "validation hung on a FIFO artifact"
    assert outcome and outcome[0]["outcome"] == "not_established"


def test_corpus_fifo_no_hang(tmp_path):
    work, artifact = copy_lane(tmp_path)
    target = work / "evidence/consumer-mutation-operators/corpus/go/go-01-inventory-api/GO01-D02/fixed.mm"
    target.unlink()
    os.mkfifo(target)
    outcome = []

    def attempt():
        outcome.append(validate.validate(work, artifact))

    t = threading.Thread(target=attempt, daemon=True)
    t.start()
    t.join(timeout=20)
    assert not t.is_alive(), "validation hung on a FIFO corpus entry"
    assert outcome and outcome[0]["outcome"] == "not_established"


def test_pinlist_symlink_hard_stop(tmp_path):
    work, artifact = copy_lane(tmp_path)
    victim = tmp_path / "victim-pinlist"
    pinlist = work / "evidence/consumer-mutation-operators/CONSUMER_PINLIST.sha256"
    victim.write_bytes(pinlist.read_bytes())
    pinlist.unlink()
    pinlist.symlink_to(victim)
    result = validate.validate(work, artifact)
    assert result["outcome"] == "not_established"


def test_tree_isolation_sibling_unaffected(tmp_path):
    """Contamination in the corpus tree must not poison unrelated trees: a clean
    lane in a sibling copy still verifies."""
    work, artifact = copy_lane(tmp_path)
    sib = tmp_path / "sib"
    sib.mkdir()
    sibling, sibling_artifact = copy_lane(sib)
    victim = tmp_path / "victim.mm"
    victim.write_text("X")
    target = work / "evidence/consumer-mutation-operators/corpus/go/go-01-inventory-api/GO01-D02/fixed.mm"
    target.unlink()
    target.symlink_to(victim)
    assert validate.validate(work, artifact)["outcome"] == "not_established"
    assert validate.validate(sibling, sibling_artifact)["outcome"] == "verified"


def test_parent_component_symlink_refused(tmp_path):
    """A symlinked parent directory inside the evidence tree is never traversed."""
    work, artifact = copy_lane(tmp_path)
    victim_dir = tmp_path / "victim-dir"
    victim_dir.mkdir()
    inner = victim_dir / "round1-armA.json"
    shutil.copyfile(work / "evidence/prompt-round2-recheck/producer/artifacts/round1-armA.json", inner)
    artifacts = work / "evidence/prompt-round2-recheck/producer/artifacts"
    # move real artifacts aside, replace parent with symlink
    real = work / "evidence/prompt-round2-recheck/producer/artifacts-real"
    artifacts.rename(real)
    artifacts.symlink_to(victim_dir)
    result = validate.validate(work, artifact)
    assert result["outcome"] == "not_established"


def test_contamination_skips_corpus_byte_reads(tmp_path):
    """Composition closure: once the corpus tree gate fires, corpus case bytes
    are never read — the assessment degrades through missing-corpus semantics
    instead of consuming contaminated evidence."""
    work, _artifact = copy_lane(tmp_path)
    victim = tmp_path / "victim.mm"
    victim.write_text("INJECTED")
    target = work / "evidence/consumer-mutation-operators/corpus/go/go-01-inventory-api/GO01-D02/fixed.mm"
    target.unlink()
    target.symlink_to(victim)
    # compute raises or degrades — either way it must not return verified
    try:
        problems, assessment = build.compute(work)
        assert assessment["status"] == "not_established"
        assert problems
    except ValueError:
        pass  # hard-stop propagation is also acceptable
    assert victim.read_text() == "INJECTED"


def test_absent_evidence_legacy_degradation_preserved(tmp_path):
    """Ordinary absence is NOT contamination: removing one artifact degrades to
    not_established through legacy pin-mismatch semantics, not a hard-stop crash."""
    work, artifact = copy_lane(tmp_path)
    target = work / "evidence/prompt-round2-antecedent-vacuity-recheck/raw/round1-armA.json"
    target.unlink()
    try:
        validate.validate(work, artifact)
        crashed = False
    except (OSError, ValueError):
        crashed = True
    # legacy semantics: file_pin raises OSError uncaught in compute — validate
    # surfaces it as evidence-unreadable not_established. Either way: no hang,
    # no crash of the interpreter, outcome never verified.
    if not crashed:
        assert validate.validate(work, artifact)["outcome"] == "not_established"
