"""R6a containment regression tests for the iteration-2 replay kernel.

Pre-migration, ``artifact_path`` accepted any lexically-plausible ``artifact://``
reference whose target satisfied ``is_file()`` — which follows symlinks — so a
bundle entry symlinked to an outside victim was returned as a normal path and
the victim's bytes were read as evidence. These tests pin the closure: symlink
or non-regular targets are rejected before a single byte is read, regardless
of whether the victim content is byte-identical to the pinned artifact.
"""
from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import replay_iteration2_measurement_stage01 as stage01


@pytest.fixture()
def tree(tmp_path):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    victim = tmp_path / "victim"
    victim.write_bytes(b"VICTIM-BYTES")
    return tmp_path, bundle, victim


def test_reviewer_repro_artifact_symlink_zero_read(tree):
    """Reviewer repro regression: artifact://x symlinked to an outside victim."""
    _tmp, bundle, victim = tree
    (bundle / "x").symlink_to(victim)
    problems = []
    path = stage01.artifact_path(bundle, "artifact://x", "demo", problems)
    assert path is None
    assert problems  # closure problem reported
    assert victim.read_bytes() == b"VICTIM-BYTES"  # victim unchanged


def test_byte_identical_symlink_victim_never_read(tree):
    """Even a byte-identical symlink victim is never followed.

    Victim kept inside the bundle here so the escape check cannot fire first —
    the lstat-based symlink refusal itself must reject it.
    """
    _tmp, bundle, _victim = tree
    inner = bundle / "inner-victim"
    inner.write_bytes(b"pinned artifact bytes")
    (bundle / "x").symlink_to(inner)
    problems = []
    assert stage01.artifact_path(bundle, "artifact://x", "demo", problems) is None
    assert any("symlink" in p for p in problems)


def test_outside_symlink_victim_escape_closure(tree):
    """A symlink escaping the bundle root is refused before any read."""
    _tmp, bundle, victim = tree
    victim.write_bytes(b"pinned artifact bytes")
    (bundle / "x").symlink_to(victim)
    problems = []
    assert stage01.artifact_path(bundle, "artifact://x", "demo", problems) is None
    assert problems


def test_differing_symlink_victim_never_read(tree):
    _tmp, bundle, victim = tree
    (bundle / "x").symlink_to(victim)
    problems = []
    assert stage01.artifact_path(bundle, "artifact://x", "demo", problems) is None


def test_parent_component_symlink_refused(tree):
    """Ancestor closure: a symlinked parent inside the root is never traversed."""
    tmp, bundle, _victim = tree
    outside = tmp / "outside"
    outside.mkdir()
    (outside / "x").write_bytes(b"secret")
    (bundle / "sub").symlink_to(outside)
    problems = []
    assert stage01.artifact_path(bundle, "artifact://sub/x", "demo", problems) is None
    assert any("symlink" in p for p in problems)


def test_fifo_target_no_hang(tree):
    """FIFO target must be refused without opening — a blocking open would hang."""
    _tmp, bundle, _victim = tree
    os.mkfifo(bundle / "pipe")
    problems = []
    result = []

    def attempt():
        result.append(stage01.artifact_path(bundle, "artifact://pipe", "demo", problems))

    t = threading.Thread(target=attempt, daemon=True)
    t.start()
    t.join(timeout=5)
    assert not t.is_alive(), "artifact_path hung on a FIFO target"
    assert result == [None]
    assert any("not a regular file" in p for p in problems)


def test_directory_target_refused(tree):
    _tmp, bundle, _victim = tree
    (bundle / "dir").mkdir()
    problems = []
    assert stage01.artifact_path(bundle, "artifact://dir", "demo", problems) is None


@pytest.mark.parametrize(
    "reference",
    [
        "artifact:///etc/passwd",  # absolute after prefix strip
        "artifact://../escape",  # dot-dot traversal
        "artifact://a/../../escape",  # embedded traversal
        "artifact://a//b",  # non-normalized empty component
        "artifact://a/./b",  # non-normalized dot component
        "artifact://a\\b",  # backslash carrier
        "artifact://",  # empty
        "artifact://~root/x",  # tilde
        "not-artifact://x",  # missing scheme
    ],
)
def test_unsafe_references_rejected(tree, reference):
    _tmp, bundle, _victim = tree
    problems = []
    assert stage01.artifact_path(bundle, reference, "demo", problems) is None
    assert problems


def test_sibling_isolation(tree):
    """Closure rejects in one bundle but must not disturb a clean sibling tree."""
    tmp, bundle, victim = tree
    sibling = tmp / "sibling"
    sibling.mkdir()
    payload = sibling / "x"
    payload.write_bytes(b"clean artifact")
    (bundle / "x").symlink_to(victim)
    dirty = []
    assert stage01.artifact_path(bundle, "artifact://x", "demo", dirty) is None
    clean = []
    path = stage01.artifact_path(sibling, "artifact://x", "demo", clean)
    assert path is not None and not clean
    assert path.read_bytes() == b"clean artifact"


def test_clean_artifact_read_nonvacuity(tree):
    """Non-vacuity: a regular in-bundle file is returned and readable."""
    _tmp, bundle, _victim = tree
    (bundle / "x").write_bytes(b"real evidence bytes")
    problems = []
    path = stage01.artifact_path(bundle, "artifact://x", "demo", problems)
    assert path is not None
    assert problems == []
    assert path.read_bytes() == b"real evidence bytes"


def test_clean_nested_artifact_read(tree):
    _tmp, bundle, _victim = tree
    (bundle / "iteration2" / "vacuity" / "PY01-D01").mkdir(parents=True)
    (bundle / "iteration2" / "vacuity" / "PY01-D01" / "run1").write_bytes(b"{}")
    problems = []
    path = stage01.artifact_path(bundle, "artifact://iteration2/vacuity/PY01-D01/run1", "demo", problems)
    assert path is not None and problems == []


def test_safe_sidecar_path_symlink_refused(tree):
    tmp, _bundle, victim = tree
    sidecar = tmp / "sidecar"
    sidecar.mkdir()
    (sidecar / "executor").symlink_to(victim)
    problems = []
    assert stage01.safe_sidecar_path(sidecar, "executor", "demo", problems) is None
    assert victim.read_bytes() == b"VICTIM-BYTES"


def test_safe_sidecar_path_fifo_no_hang(tree):
    tmp, _bundle, _victim = tree
    sidecar = tmp / "sidecar"
    sidecar.mkdir()
    os.mkfifo(sidecar / "fifo")
    problems = []
    result = []

    def attempt():
        result.append(stage01.safe_sidecar_path(sidecar, "fifo", "demo", problems))

    t = threading.Thread(target=attempt, daemon=True)
    t.start()
    t.join(timeout=5)
    assert not t.is_alive()
    assert result == [None]


def test_safe_sidecar_traversal_rejected(tree):
    tmp, _bundle, _victim = tree
    sidecar = tmp / "sidecar"
    sidecar.mkdir()
    for rel in ("../escape", "/abs", "a//b", "a/./b"):
        problems = []
        assert stage01.safe_sidecar_path(sidecar, rel, "demo", problems) is None
        assert problems


def test_guarded_path_fixed_read_nonvacuity(tree):
    """Clean nonvacuity for the fixed-read helper: >0 bytes flow through."""
    _tmp, bundle, _victim = tree
    (bundle / "plan.json").write_bytes(b'{"plan": true}')
    problems = []
    path = stage01.guarded_path(bundle, "plan.json", "demo", problems)
    assert path is not None and problems == []
    data = path.read_bytes()
    assert len(data) > 0
    doc = stage01.parse_guarded(bundle, "plan.json", "demo", problems)
    assert doc == {"plan": True}


def test_guarded_path_symlink_zero_read(tree):
    _tmp, bundle, victim = tree
    (bundle / "plan.json").symlink_to(victim)
    problems = []
    assert stage01.guarded_path(bundle, "plan.json", "demo", problems) is None
    assert problems
    assert victim.read_bytes() == b"VICTIM-BYTES"


def test_row_evidence_composite_path_carrier_rejected(tree):
    """A hostile defect id inside a composed row-evidence path is refused."""
    _tmp, bundle, _victim = tree
    evil_cid = "../../evil"
    rel = f"iteration2/row-evidence/{evil_cid}/run1"
    problems = []
    assert stage01.guarded_path(bundle, rel, "row evidence", problems) is None


def test_real_round3_stage1_clean_nonvacuity():
    """Real vendored evidence stays byte-clean post-migration (regression anchor)."""
    repo = Path(__file__).resolve().parent.parent
    bundle = repo / "evidence" / "iteration2-real-bundles" / "round3"
    if not bundle.is_dir():
        pytest.skip("round3 real bundle not vendored")
    result, code = stage01.replay_stage1(bundle)
    assert code == 0
    assert result["outcome"] == "verified"
    assert result["problems"] == []
    assert result["rows_reapplied"] > 0
