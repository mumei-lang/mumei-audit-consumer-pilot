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


# --- #411 blocking round: regression-driver nested-root closure ---

import json

import check_iteration2_validator_regression as checkmod


def _driver_fixture(root: Path, rounds: dict):
    (root / "tests/fixtures").mkdir(parents=True)
    (root / "tests/fixtures/iteration2-validator-regression-manifest.json").write_text(
        json.dumps({
            "schema": "mumei-audit-consumer-pilot.iteration2-validator-regression-fixture/v0",
            "rounds": rounds,
        })
    )


ROUNDX_EXP = {"roundX": {"stage1_rows": 0, "stage3_rows": 0, "persisted_verified": ["artifact.json"]}}


def test_driver_overlay_symlink_reviewer_repro(tmp_path):
    """#411 reviewer repro: consumer_verification symlinked to an outside tree —
    persisted_verified must stay 0 and no outside byte is accepted."""
    _driver_fixture(tmp_path, ROUNDX_EXP)
    bundle = tmp_path / "evidence/iteration2-real-bundles/roundX"
    bundle.mkdir(parents=True)
    outside = tmp_path / "outside-overlay"
    outside.mkdir()
    victim = outside / "artifact.json"
    victim.write_text('{"outcome":"verified","problems":[]}')
    (bundle / "consumer_verification").symlink_to(outside)
    result = checkmod.check(tmp_path)
    assert result["rounds"]["roundX"]["persisted_verified"] == 0
    assert result["outcome"] == "not_established"
    assert any("symlink" in p for p in result["problems"])
    assert victim.read_text() == '{"outcome":"verified","problems":[]}'


def test_driver_round_bundle_root_symlink_closed(tmp_path):
    """Round bundle root symlink: stages must not run, zero bytes read."""
    _driver_fixture(tmp_path, ROUNDX_EXP)
    outside = tmp_path / "outside-round"
    (outside / "consumer_verification").mkdir(parents=True)
    (outside / "consumer_verification" / "artifact.json").write_text('{"outcome":"verified","problems":[]}')
    base = tmp_path / "evidence/iteration2-real-bundles"
    base.mkdir(parents=True)
    (base / "roundX").symlink_to(outside)
    result = checkmod.check(tmp_path)
    rr = result["rounds"]["roundX"]
    assert rr["persisted_verified"] == 0
    assert rr["stage1"] == "not_run"
    assert any("symlink" in p for p in result["problems"])


def test_driver_nested_ancestor_symlink_closed(tmp_path):
    """Ancestor closure: iteration2-real-bundles itself symlinked is refused."""
    _driver_fixture(tmp_path, ROUNDX_EXP)
    outside = tmp_path / "outside-tree"
    (outside / "roundX" / "consumer_verification").mkdir(parents=True)
    (outside / "roundX" / "consumer_verification" / "artifact.json").write_text('{"outcome":"verified","problems":[]}')
    (tmp_path / "evidence").mkdir()
    (tmp_path / "evidence/iteration2-real-bundles").symlink_to(outside)
    result = checkmod.check(tmp_path)
    assert result["rounds"]["roundX"]["persisted_verified"] == 0
    assert any("symlink" in p for p in result["problems"])


def test_driver_overlay_byte_identical_symlink_victim(tmp_path):
    """Even a byte-identical outside victim is never accepted through the symlink."""
    _driver_fixture(tmp_path, ROUNDX_EXP)
    bundle = tmp_path / "evidence/iteration2-real-bundles/roundX"
    bundle.mkdir(parents=True)
    payload = '{"outcome":"verified","problems":[]}'
    outside = tmp_path / "outside-overlay"
    outside.mkdir()
    (outside / "artifact.json").write_text(payload)
    (bundle / "consumer_verification").symlink_to(outside)
    result = checkmod.check(tmp_path)
    assert result["rounds"]["roundX"]["persisted_verified"] == 0


def test_driver_overlay_fifo_no_hang(tmp_path):
    """FIFO at the overlay artifact path: closure refuses without opening."""
    import threading
    _driver_fixture(tmp_path, ROUNDX_EXP)
    overlay = tmp_path / "evidence/iteration2-real-bundles/roundX/consumer_verification"
    overlay.mkdir(parents=True)
    os.mkfifo(overlay / "artifact.json")
    outcome = []

    def attempt():
        outcome.append(checkmod.check(tmp_path))

    t = threading.Thread(target=attempt, daemon=True)
    t.start()
    t.join(timeout=10)
    assert not t.is_alive(), "driver hung on a FIFO overlay artifact"
    assert outcome[0]["rounds"]["roundX"]["persisted_verified"] == 0


def test_driver_round7_root_symlink_closed(tmp_path):
    """round7 root symlink: the shared report bytes must not be read through it."""
    rounds = {"round7/rust": {"stage1_rows": 0, "stage3_rows": 0, "stage5_rows": 0, "stage5_refused_rows": 0, "persisted_verified": []}}
    _driver_fixture(tmp_path, rounds)
    base = tmp_path / "evidence/iteration2-real-bundles"
    base.mkdir(parents=True)
    lane = base / "round7"
    lane.mkdir()
    outside = tmp_path / "outside-rust"
    outside.mkdir()
    (outside / "consumer_verification").mkdir()
    (lane / "rust").symlink_to(outside)
    victim = tmp_path / "outside-report.md"
    victim.write_text("INJECTED REPORT")
    (base / "round7" / "round7-measurement-report.md").symlink_to(victim)
    result = checkmod.check(tmp_path)
    rr = result["rounds"]["round7/rust"]
    assert rr["persisted_verified"] == 0
    assert any("symlink" in p for p in result["problems"])
    assert victim.read_text() == "INJECTED REPORT"


def test_driver_nonregular_bundle_root_closed(tmp_path):
    """A regular file where the round bundle directory should be is not a tree."""
    _driver_fixture(tmp_path, ROUNDX_EXP)
    base = tmp_path / "evidence/iteration2-real-bundles"
    base.mkdir(parents=True)
    (base / "roundX").write_text("not a directory")
    result = checkmod.check(tmp_path)
    rr = result["rounds"]["roundX"]
    assert rr["persisted_verified"] == 0
    assert any("not a real directory" in p for p in result["problems"])


def test_driver_round7_report_symlink_zero_read_reviewer_repro(tmp_path):
    """#411 blocking round-2 reviewer repro: the round7 measurement report symlinked
    to an outside victim — victim bytes must be read zero times even though stage5
    treats its report argument as trusted input."""
    rounds = {"round7/rust": {"stage1_rows": 0, "stage3_rows": 0, "stage5_rows": 0, "stage5_refused_rows": 0, "persisted_verified": []}}
    _driver_fixture(tmp_path, rounds)
    lane = tmp_path / "evidence/iteration2-real-bundles/round7/rust"
    lane.mkdir(parents=True)
    report_path = tmp_path / "evidence/iteration2-real-bundles/round7/round7-measurement-report.md"
    victim = tmp_path / "outside-report.md"
    victim.write_text("INJECTED REPORT")
    report_path.symlink_to(victim)

    victim_resolved = victim.resolve()
    orig_bytes = Path.read_bytes
    orig_text = Path.read_text
    hits = []

    def spy_bytes(self, *a, **k):
        # resolve(strict=False) never raises for missing paths, so no guard needed
        if Path(self).resolve() == victim_resolved:
            hits.append(str(self))
        return orig_bytes(self, *a, **k)

    def spy_text(self, *a, **k):
        if Path(self).resolve() == victim_resolved:
            hits.append(str(self))
        return orig_text(self, *a, **k)

    Path.read_bytes = spy_bytes
    Path.read_text = spy_text
    try:
        result = checkmod.check(tmp_path)
    finally:
        Path.read_bytes = orig_bytes
        Path.read_text = orig_text
    assert hits == [], f"victim bytes read through symlinked report path: {hits}"
    assert any("symlink" in p for p in result["problems"])
    assert result["rounds"]["round7/rust"]["stage5"] == "not_run"
    assert victim.read_text() == "INJECTED REPORT"


def test_driver_round7_report_fifo_no_hang(tmp_path):
    """FIFO round7 report: closure refuses and stage5 is never entered — no hang."""
    import threading
    rounds = {"round7/rust": {"stage1_rows": 0, "stage3_rows": 0, "stage5_rows": 0, "stage5_refused_rows": 0, "persisted_verified": []}}
    _driver_fixture(tmp_path, rounds)
    lane = tmp_path / "evidence/iteration2-real-bundles/round7/rust"
    lane.mkdir(parents=True)
    report_path = tmp_path / "evidence/iteration2-real-bundles/round7/round7-measurement-report.md"
    os.mkfifo(report_path)
    outcome = []

    def attempt():
        outcome.append(checkmod.check(tmp_path))

    t = threading.Thread(target=attempt, daemon=True)
    t.start()
    t.join(timeout=10)
    assert not t.is_alive(), "driver hung on a FIFO round7 report"
    assert outcome[0]["rounds"]["round7/rust"]["stage5"] == "not_run"
