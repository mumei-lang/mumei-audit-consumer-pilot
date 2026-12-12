"""Tests for the canonical closed-world containment helpers (F2/F3 migration).

Every unsafe shape must be rejected fail-closed, never sanitized into
acceptance, and no write may escape, overwrite, or follow a symlink. The
mutation regressions at the bottom prove the tests are non-vacuous: with the
guard removed the malicious write succeeds and the test asserts it must not.
"""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import evidence_containment as ec

# --- strict_relpath truth table -------------------------------------------

VALID = [
    "a",
    "a/b",
    "scenarios/x/y.py",
    "scripts/recheck.py",
    "a-b_c.d/e",
]
INVALID = [
    "",
    "/",
    "/etc/passwd",
    "a/../b",
    "..",
    "../a",
    "a/./b",
    "./a",
    "a//b",
    "a/",
    "//a",
    "~/x",
    "c:/x",
    "C:/x",
    "a\\b",
    "a\x00b",
    None,
    42,
    ["a"],
    "a/./",
    "a/../",
]


@pytest.mark.parametrize("value", VALID)
def test_strict_relpath_accepts_confined(value):
    assert ec.strict_relpath(value) == value


@pytest.mark.parametrize("value", INVALID)
def test_strict_relpath_rejects_unsafe(value):
    assert ec.strict_relpath(value) is None


def test_strict_relpath_prefixed_enforces_allowlist():
    assert ec.strict_relpath_prefixed("scenarios/a", ("scenarios/",)) == "scenarios/a"
    assert ec.strict_relpath_prefixed("scripts/a", ("scenarios/",)) is None
    assert ec.strict_relpath_prefixed("scenarios/../scripts/x", ("scenarios/", "scripts/")) is None
    assert ec.strict_relpath_prefixed("scripts/x", ("scenarios/", "scripts/")) == "scripts/x"
    # prefix-shape is not a component-boundary bypass: 'scenariosx/' must not pass 'scenarios/' only by string prefix when the allowlist entry ends with '/'
    assert ec.strict_relpath_prefixed("scenariosx/a", ("scenarios/",)) is None


# --- write_target_problems -------------------------------------------------

def test_write_target_problems_clean(tmp_path):
    assert ec.write_target_problems(tmp_path, "a/b/c.txt") == []


def test_write_target_problems_rejects_traversal(tmp_path):
    problems = ec.write_target_problems(tmp_path, "../evil")
    assert problems and "strict" in problems[0]


def test_write_target_problems_rejects_existing_file(tmp_path):
    (tmp_path / "x.txt").write_bytes(b"here")
    problems = ec.write_target_problems(tmp_path, "x.txt")
    assert any("already exists" in p for p in problems)


def test_write_target_problems_rejects_symlink_target(tmp_path):
    real = tmp_path / "real.txt"
    real.write_bytes(b"r")
    os.symlink(real, tmp_path / "link.txt")
    problems = ec.write_target_problems(tmp_path, "link.txt")
    assert any("symlink" in p for p in problems)


def test_write_target_problems_rejects_symlink_parent(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    os.symlink(outside, tmp_path / "linkdir")
    problems = ec.write_target_problems(tmp_path, "linkdir/evil.txt")
    assert problems, "symlinked parent component must be rejected"


def test_write_target_problems_rejects_symlink_parent_escape(tmp_path):
    escape = tmp_path.parent / f"escape-{os.getpid()}"
    escape.mkdir(exist_ok=True)
    try:
        os.symlink(escape, tmp_path / "uplink")
        problems = ec.write_target_problems(tmp_path, "uplink/evil.txt")
        assert problems
    finally:
        (tmp_path / "uplink").unlink()
        escape.rmdir()


def test_write_target_problems_rejects_file_dir_prefix_conflict(tmp_path):
    (tmp_path / "blocker").write_bytes(b"f")
    problems = ec.write_target_problems(tmp_path, "blocker/child.txt")
    assert any("existing file" in p for p in problems)


# --- safe_write_bytes ------------------------------------------------------

def test_safe_write_bytes_positive(tmp_path):
    assert ec.safe_write_bytes(tmp_path, "a/b.txt", b"payload") is None
    assert (tmp_path / "a/b.txt").read_bytes() == b"payload"
    # atomic write leaves no temporary sibling behind
    assert not (tmp_path / "a/b.txt.tmp-containment-write").exists()


def test_safe_write_bytes_refuses_overwrite(tmp_path):
    assert ec.safe_write_bytes(tmp_path, "x.txt", b"one") is None
    error = ec.safe_write_bytes(tmp_path, "x.txt", b"two")
    assert error is not None
    assert (tmp_path / "x.txt").read_bytes() == b"one"


def test_safe_write_bytes_nonatomic_also_refuses_overwrite(tmp_path):
    assert ec.safe_write_bytes(tmp_path, "x.txt", b"one", atomic=False) is None
    assert ec.safe_write_bytes(tmp_path, "x.txt", b"two", atomic=False) is not None
    assert (tmp_path / "x.txt").read_bytes() == b"one"


@pytest.mark.parametrize("evil", ["../evil.txt", "/abs-evil", "a/../../evil.txt", "a\\evil"])
def test_safe_write_bytes_traversal_writes_nothing(tmp_path, evil):
    error = ec.safe_write_bytes(tmp_path, evil, b"x")
    assert error is not None
    survivors = [p for p in Path(tmp_path).parent.glob("evil*") if p.is_file()]
    assert not survivors
    assert list(tmp_path.iterdir()) == []


def test_safe_write_bytes_never_follows_symlink(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    os.symlink(outside, tmp_path / "linkdir")
    error = ec.safe_write_bytes(tmp_path, "linkdir/evil.txt", b"x")
    assert error is not None
    assert not (outside / "evil.txt").exists()


def test_safe_write_bytes_refuses_symlink_target(tmp_path):
    real = tmp_path / "real.txt"
    real.write_bytes(b"r")
    os.symlink(real, tmp_path / "link.txt")
    assert ec.safe_write_bytes(tmp_path, "link.txt", b"x") is not None
    assert real.read_bytes() == b"r"


def test_safe_write_bytes_file_dir_prefix_conflict_no_crash(tmp_path):
    (tmp_path / "blocker").write_bytes(b"f")
    error = ec.safe_write_bytes(tmp_path, "blocker/child.txt", b"x")
    assert error is not None  # fail-closed problem, never a traceback


def test_safe_write_text_roundtrip(tmp_path):
    assert ec.safe_write_text(tmp_path, "out/report.json", '{"a": 1}') is None
    assert (tmp_path / "out/report.json").read_text() == '{"a": 1}'


def test_safe_write_bytes_deep_nesting(tmp_path):
    rel = "/".join(["d"] * 8) + "/leaf.bin"
    assert ec.safe_write_bytes(tmp_path, rel, b"z") is None
    assert (tmp_path / rel).read_bytes() == b"z"


# --- mutation regressions (non-vacuity proofs) ------------------------------

def test_mutation_regression_naive_write_would_escape(tmp_path):
    """Mutation proof: the naive write the helper replaces (the pre-#389
    shape) really does escape — so a regression back to it is observable."""
    evil = tmp_path.parent / f"evil-mutation-{os.getpid()}.txt"
    if evil.exists():
        evil.unlink()
    rel = f"../{evil.name}"
    # naive shape writes outside; the canonical helper must not
    naive_target = tmp_path / rel
    naive_target.parent.mkdir(parents=True, exist_ok=True)
    naive_target.write_bytes(b"x")  # demonstrates the naive escape works
    assert evil.exists()
    evil.unlink()
    assert ec.safe_write_bytes(tmp_path, rel, b"x") is not None
    assert not evil.exists()


def test_mutation_regression_prefix_startswith_alone_passes_traversal():
    """Mutation proof: a startswith filter alone (the pre-#389 shape) accepts
    the traversal the canonical validator rejects."""
    value = "scenarios/../../evil"
    assert value.startswith(("scenarios/", "scripts/"))  # naive filter passes
    assert ec.strict_relpath_prefixed(value, ("scenarios/", "scripts/")) is None


# --- integration: canonical adoption ----------------------------------------

def test_recheck_decision_application_uses_canonical_helpers():
    src = (ROOT / "scripts/recheck_decision_application.py").read_text()
    assert "import evidence_containment" in src
    assert "evidence_containment.strict_relpath_prefixed" in src
    assert "evidence_containment.safe_write_bytes" in src
    # the duplicated local validation body is gone — no inline component scan
    assert 'parts = value.split("/")' not in src


def test_recheck_decision_packets_uses_canonical_helpers():
    src = (ROOT / "scripts/recheck_decision_packets.py").read_text()
    assert "import evidence_containment" in src
    assert "evidence_containment.strict_relpath(" in src
    # the hand-rolled posixpath normpath check is gone
    assert "posixpath.normpath" not in src
