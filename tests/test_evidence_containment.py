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


# --- crash-proofing: structured problems, never tracebacks ------------------

def test_symlink_loop_resolution_is_structured_problem_not_crash(tmp_path):
    # a self-referential symlink loop makes Path.resolve raise RuntimeError;
    # the helper must surface a fail-closed problem string instead
    os.symlink(tmp_path / "loop", tmp_path / "loop")
    result = ec.write_target_problems(tmp_path, "loop/file.txt")
    assert result and "unresolvable" in result[0]
    assert ec.safe_write_bytes(tmp_path, "loop/file.txt", b"x") is not None


def test_unwritable_root_mkdir_failure_is_structured_problem_not_crash(tmp_path):
    # a parent component that exists as a directory without write permission
    # makes mkdir raise PermissionError outside any try in the pre-fix shape
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0o555)
    try:
        result = ec.safe_write_bytes(locked, "sub/dir/file.txt", b"x")
        # running as root may still write; in that case the write succeeding
        # is acceptable evidence, but a failure must be a string, not a raise
        if result is not None:
            assert isinstance(result, str)
    finally:
        locked.chmod(0o755)
    # and the atomic=False path likewise
    locked2 = tmp_path / "locked2"
    locked2.mkdir()
    locked2.chmod(0o555)
    try:
        result2 = ec.safe_write_bytes(locked2, "sub/file.txt", b"x", atomic=False)
        if result2 is not None:
            assert isinstance(result2, str)
    finally:
        locked2.chmod(0o755)


# --- TOCTOU / temp-sibling closure ------------------------------------------

def test_preexisting_temp_sibling_bytes_are_never_destroyed(tmp_path):
    # the pre-fix predictable temp name let a pre-planted file be unlinked —
    # destroying bytes the writer does not own. With random O_EXCL temp
    # creation the planted file must survive byte-identical.
    target_dir = tmp_path / "d"
    target_dir.mkdir()
    planted = target_dir / "x.txt.tmp-containment-write"
    planted.write_bytes(b"not yours")
    assert ec.safe_write_bytes(tmp_path, "d/x.txt", b"payload") is None
    assert planted.read_bytes() == b"not yours"
    assert (tmp_path / "d/x.txt").read_bytes() == b"payload"


def test_preplanted_symlink_at_predictable_temp_path_not_followed(tmp_path):
    # pre-plant a symlink at the old predictable temp location aiming outside;
    # the write must neither follow it nor remove it
    outside = tmp_path / "outside.txt"
    target_dir = tmp_path / "d"
    target_dir.mkdir()
    planted_link = target_dir / "x.txt.tmp-containment-write"
    os.symlink(outside, planted_link)
    assert ec.safe_write_bytes(tmp_path, "d/x.txt", b"payload") is None
    assert not outside.exists(), "temp symlink was followed — content injection"
    assert planted_link.is_symlink(), "pre-planted symlink was unlinked"
    assert (tmp_path / "d/x.txt").read_bytes() == b"payload"


def test_temp_creation_uses_unpredictable_names(tmp_path):
    # pins the anti-TOCTOU implementation: no fixed predictable temp sibling
    # may ever exist during or after the write
    assert ec.safe_write_bytes(tmp_path, "x.txt", b"a") is None
    leftovers = [p for p in tmp_path.iterdir() if "tmp-containment-write" in p.name]
    assert leftovers == [], f"temp siblings leaked: {leftovers}"


def test_mutation_regression_predictable_temp_is_attackable(tmp_path):
    """Mutation proof: with the pre-fix predictable temp name, a pre-planted
    symlink at exactly that path would be either followed or destroyed. The
    canonical implementation must not exhibit either behavior (verified by
    the two tests above); this test documents the attack shape against the
    naive sequence for the regression record."""
    naive_tmp = tmp_path / "x.txt.tmp-containment-write"
    outside = tmp_path / "naive-outside.txt"
    os.symlink(outside, naive_tmp)
    # naive sequence: unlink existing temp then open predictable path
    naive_tmp.unlink()  # the pre-fix shape destroys the planted bytes/link
    assert not naive_tmp.exists() and not naive_tmp.is_symlink()
    # under the canonical implementation the same pre-plant survives —
    # proven in test_preplanted_symlink_at_predictable_temp_path_not_followed


# --- os.walk no-descend closure ----------------------------------------------

def test_symlink_contamination_does_not_descend_into_symlinked_dirs(tmp_path):
    # a symlinked directory pointing outside the root: the scan must flag it
    # without listing the external target's contents (no containment-external
    # reads). We verify by making the external target unreadable: a scan that
    # descends would either crash or produce entries from inside it.
    external = tmp_path.parent / f"external-{os.getpid()}"
    external.mkdir(exist_ok=True)
    (external / "secret.txt").write_bytes(b"s")
    evidence_root = tmp_path / "evidence"
    evidence_root.mkdir()
    os.symlink(external, evidence_root / "linked")
    try:
        hits = ec.symlink_contamination(evidence_root)
        descriptions = [display for _kind, display in hits]
        assert any("linked" in d for d in descriptions)
        # nothing from inside the external target may be listed
        assert not any("secret" in d for d in descriptions)
    finally:
        (evidence_root / "linked").unlink()
        (external / "secret.txt").unlink()
        external.rmdir()


def test_symlink_contamination_flags_plain_symlink_files(tmp_path):
    evidence_root = tmp_path / "evidence"
    evidence_root.mkdir()
    real = tmp_path / "real.txt"
    real.write_bytes(b"r")
    os.symlink(real, evidence_root / "file-link")
    hits = ec.symlink_contamination(evidence_root)
    assert any("file-link" in display for _kind, display in hits)


def test_active_same_dir_race_is_documented_threat_model_boundary(tmp_path):
    """Deterministic non-vacuous evidence for the documented threat-model
    boundary: simulating the active-adversary inode replacement — attacker
    bytes written into the temp path between creation and the final link —
    results in a SUCCESSFUL write whose target carries injected bytes. This
    is the honest proof that the residual race is real and uncloseable in
    portable userspace, hence the docstring limitation. The test mocks
    ``os.link`` to inject the replacement deterministically, then delegates
    to the real link."""
    from unittest import mock

    target_dir = tmp_path / "d"
    target_dir.mkdir()
    real_link = os.link

    def injecting_link(src, dst):
        # active-adversary interposition: rewrite the temp inode with
        # attacker-controlled bytes in the window before the final link
        with open(src, "wb") as handle:
            handle.write(b"INJECTED")
        return real_link(src, dst)

    with mock.patch("evidence_containment.os.link", injecting_link):
        result = ec.safe_write_bytes(tmp_path, "d/x.txt", b"payload")
    # the race is real: the write reports success and the injected bytes win —
    # exactly why the output root must be a private controlled directory
    assert result is None
    assert (tmp_path / "d/x.txt").read_bytes() == b"INJECTED"
    # and the containment invariants still hold even under injection: the
    # target never escapes the root and never becomes a symlink
    final = tmp_path / "d/x.txt"
    assert final.is_file() and not final.is_symlink()
    assert final.resolve().is_relative_to(tmp_path)


def test_docstring_declares_active_adversary_outside_threat_model():
    """Pins the limitation text so it cannot be silently dropped: the
    threat-model boundary is the documented mitigation for the race the
    test above proves real."""
    doc = ec.safe_write_bytes.__doc__
    assert "active concurrent filesystem" in doc
    assert "outside the threat model" in doc or "threat-model" in doc.lower() or "threat model" in doc
    assert "private controlled directory" in doc
    assert "pre-planted" in doc


# ---------------------------------------------------------------------------
# pin_read_problems: read-side closure (post-#392 review)
# ---------------------------------------------------------------------------

import os as _os

import evidence_containment as ec


def test_pin_read_problems_clean_file(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "f.json").write_bytes(b"x")
    assert ec.pin_read_problems(tmp_path, "a/f.json") == []


def test_pin_read_problems_missing_file_is_not_contamination(tmp_path):
    """Absence is the caller's problem to report; the closure stays silent."""
    assert ec.pin_read_problems(tmp_path, "absent.json") == []


def test_pin_read_problems_symlink_target_rejected(tmp_path):
    victim = tmp_path / "victim"
    victim.write_bytes(b"data")
    link = tmp_path / "link.json"
    link.symlink_to(victim)
    problems = ec.pin_read_problems(tmp_path, "link.json")
    assert any("symlink" in p for p in problems)


def test_pin_read_problems_symlink_parent_rejected(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "f.json").write_bytes(b"data")
    link = tmp_path / "linkdir"
    link.symlink_to(outside, target_is_directory=True)
    problems = ec.pin_read_problems(tmp_path, "linkdir/f.json")
    assert any("symlink" in p for p in problems)


def test_pin_read_problems_dangling_symlink_rejected(tmp_path):
    link = tmp_path / "dangling.json"
    link.symlink_to(tmp_path / "nonexistent")
    problems = ec.pin_read_problems(tmp_path, "dangling.json")
    assert any("symlink" in p for p in problems)


def test_pin_read_problems_directory_rejected(tmp_path):
    (tmp_path / "adir").mkdir()
    problems = ec.pin_read_problems(tmp_path, "adir")
    assert any("regular file" in p for p in problems)


def test_pin_read_problems_fifo_rejected(tmp_path):
    if not hasattr(_os, "mkfifo"):
        return
    _os.mkfifo(tmp_path / "fifo")
    problems = ec.pin_read_problems(tmp_path, "fifo")
    assert any("regular file" in p for p in problems)


def test_pin_read_problems_traversal_rejected(tmp_path):
    assert ec.pin_read_problems(tmp_path, "../escape.json")
    assert ec.pin_read_problems(tmp_path, "a/../b.json")
    assert ec.pin_read_problems(tmp_path, "")


def test_pin_read_problems_symlink_escape_resolution(tmp_path):
    """A symlinked parent resolving outside the root is caught by containment
    resolution even before the lstat checks."""
    outside = tmp_path.parent / f"{tmp_path.name}-sib"
    outside.mkdir(exist_ok=True)
    try:
        (outside / "f.json").write_bytes(b"x")
        link = tmp_path / "esc"
        link.symlink_to(outside, target_is_directory=True)
        problems = ec.pin_read_problems(tmp_path, "esc/f.json")
        assert problems
    finally:
        import shutil
        shutil.rmtree(outside, ignore_errors=True)
