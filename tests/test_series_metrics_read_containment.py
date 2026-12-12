"""R6c: containment closure for fixed-evidence reads in the series/metrics
recomputation validators (measurement-series index, adoption-noise
longitudinal, spec-exit metrics). Proof-of-hole: byte-identical symlink
victims are never read, FIFOs never block, prompt globs only enumerate after
tree-root closure, and absence keeps legacy degradation semantics."""
import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO))

import evidence_containment as ec
import validate_measurement_series_index as msi
import validate_spec_exit_metrics as sem


def copy_repo_tree(dst):
    """Hardlink-copy the evidence/series/metrics the validators read — instant,
    and unlink+symlink replacement in tests never writes through to the repo."""
    for name in ("evidence", "series", "metrics"):
        src = REPO / name
        if src.is_dir():
            shutil.copytree(src, dst / name, copy_function=os.link)


@pytest.fixture()
def lane(tmp_path):
    copy_repo_tree(tmp_path)
    return tmp_path


def test_fixed_tree_root_problems_symlink_final(tmp_path):
    victim = tmp_path / "outside"
    victim.mkdir()
    (tmp_path / "root").mkdir()
    (tmp_path / "root" / "prompts").symlink_to(victim)
    problems = ec.fixed_tree_root_problems(tmp_path / "root", "prompts")
    assert problems and "symlink" in problems[0]


def test_fixed_tree_root_problems_parent_symlink_and_absent(tmp_path):
    (tmp_path / "root" / "a").mkdir(parents=True)
    assert ec.fixed_tree_root_problems(tmp_path / "root", "a/missing") == []
    victim = tmp_path / "victim"
    victim.mkdir()
    (tmp_path / "root" / "link").symlink_to(victim)
    assert ec.fixed_tree_root_problems(tmp_path / "root", "link/child")


def test_fixed_tree_root_problems_regular_file_final(tmp_path):
    (tmp_path / "root").mkdir()
    (tmp_path / "root" / "f").write_text("x")
    assert ec.fixed_tree_root_problems(tmp_path / "root", "f")


def test_guarded_fixed_read_byte_identical_symlink_victim(tmp_path):
    """proof-of-hole nonvacuity: a byte-identical symlink victim behind a fixed
    evidence path is read zero times — digest matching cannot save it."""
    (tmp_path / "root").mkdir()
    real = b'{"pinned": true}'
    victim = tmp_path / "root" / "victim.json"
    victim.write_bytes(real)
    (tmp_path / "root" / "pin.json").symlink_to(victim)
    problems = []
    data = ec.guarded_fixed_read_bytes(tmp_path / "root", "pin.json", "test pin", problems)
    assert data is None, "symlink victim bytes were read"
    assert problems and "symlink" in problems[0]
    # victim inside the root hits the lstat symlink refusal; a victim outside the
    # root is closed even earlier by the escape check — either way zero bytes.
    assert victim.read_bytes() == real


def test_guarded_fixed_read_fifo_no_hang(tmp_path):
    (tmp_path / "root").mkdir()
    os.mkfifo(tmp_path / "root" / "fifo.json")
    problems = []
    outcome = []

    def attempt():
        outcome.append(ec.guarded_fixed_read_bytes(tmp_path / "root", "fifo.json", "fifo", problems))

    t = threading.Thread(target=attempt, daemon=True)
    t.start()
    t.join(timeout=10)
    assert not t.is_alive(), "FIFO read blocked the validator"
    assert outcome == [None]
    assert problems and "not a regular file" in problems[0]


def test_guarded_fixed_read_absent_and_clean(tmp_path):
    (tmp_path / "root").mkdir()
    problems = []
    assert ec.guarded_fixed_read_bytes(tmp_path / "root", "absent.json", "absent", problems) is None
    assert problems == [], "absence must stay ordinary missing evidence, not contamination"
    (tmp_path / "root" / "ok.json").write_bytes(b"{}")
    assert ec.guarded_fixed_read_bytes(tmp_path / "root", "ok.json", "ok", problems) == b"{}"


def _run_validator(script, args, cwd):
    return subprocess.run(
        [sys.executable, str(REPO / "scripts" / script), *args],
        capture_output=True, text=True, cwd=cwd, timeout=120, check=False,
    )


def test_msi_round_plan_symlink_zero_read(lane):
    """round-2 plan.json symlinked to a byte-identical outside victim: the MSI
    validator must surface closure problems instead of silently recomputing
    from redirected bytes."""
    plan = lane / "evidence/iteration2-real-bundles/round2/plan.json"
    victim = lane / "outside-plan.json"
    victim.write_bytes(plan.read_bytes())
    original = plan.read_bytes()
    plan.unlink()
    plan.symlink_to(victim)
    victim_reads = []
    orig_bytes = Path.read_bytes

    def spy(self, *a, **k):
        try:
            if Path(self).resolve() == victim.resolve() and "outside-plan" in str(self):
                victim_reads.append(str(self))
        except OSError:
            pass
        return orig_bytes(self, *a, **k)

    Path.read_bytes = spy
    try:
        doc = json.loads((lane / "series/measurement-series-index/v0.json").read_text())
        problems = []
        inv = {}
        msi.deep_rounds15(lane, doc, problems, inv)
    finally:
        Path.read_bytes = orig_bytes
    assert victim_reads == [], f"symlink victim read through round-2 plan path: {victim_reads}"
    assert any("symlink" in p for p in problems)
    assert victim.read_bytes() == original


def test_msi_prompts_tree_root_symlink_closure(lane):
    """generation/prompts tree root symlinked outside: glob enumeration must be
    gated by tree-root closure — zero prompt lines read from the victim tree."""
    prompts = lane / "evidence/iteration2-real-bundles/round3/generation/prompts"
    victim_tree = lane / "outside-prompts"
    victim_tree.mkdir()
    (victim_tree / "x").mkdir()
    (victim_tree / "x" / "p.txt").write_text("defect-agnostic strengthening principles: INJECTED\n")
    real_prompts = lane / "real-prompts-backup"
    shutil.move(str(prompts), str(real_prompts))
    prompts.symlink_to(victim_tree)
    doc = json.loads((lane / "series/measurement-series-index/v0.json").read_text())
    problems = []
    msi.deep_rounds15(lane, doc, problems, {})
    assert any("symlink" in p for p in problems), f"no closure problem surfaced: {problems[:5]}"


def test_msi_clean_lane_still_verified(lane):
    """clean nonvacuity: the copied clean lane still recomputes with zero
    problems and positive verified-row inventory."""
    doc = json.loads((lane / "series/measurement-series-index/v0.json").read_text())
    problems = []
    inv = {}
    msi.deep_rounds15(lane, doc, problems, inv)
    assert problems == [], problems[:4]
    assert inv.get("round1_rows_verified", 0) > 0


def test_sem_round7_report_symlink_no_read(lane):
    report = lane / "evidence/iteration2-real-bundles/round7/round7-measurement-report.md"
    victim = lane / "outside-report.md"
    victim.write_bytes(report.read_bytes())
    report.unlink()
    report.symlink_to(victim)
    victim_reads = []
    orig_bytes = Path.read_bytes

    def spy(self, *a, **k):
        if "outside-report" in str(self):
            victim_reads.append(str(self))
        return orig_bytes(self, *a, **k)

    Path.read_bytes = spy
    try:
        problems = []
        try:
            sem.round7_expected(lane, problems)
            raised = False
        except ValueError:
            raised = True
    finally:
        Path.read_bytes = orig_bytes
    assert victim_reads == [], f"symlink victim report read: {victim_reads}"
    assert raised, "report closure failure must surface as unreadable, not silent None-parse"
    assert problems and "symlink" in problems[0]


def test_sem_round_plan_fifo_no_hang(lane):
    plan = lane / "evidence/iteration2-real-bundles/round1/plan.json"
    plan.unlink()
    os.mkfifo(plan)
    problems = []
    outcome = []

    def attempt():
        try:
            sem.check_rounds16(lane, {"metrics": []}, problems)
        except Exception as exc:  # noqa: BLE001 — degradation shape, hang is the failure mode
            outcome.append(exc.__class__.__name__)
        else:
            outcome.append("completed")

    t = threading.Thread(target=attempt, daemon=True)
    t.start()
    t.join(timeout=15)
    assert not t.is_alive(), "FIFO plan read blocked spec-exit recomputation"


def test_anl_absent_evidence_legacy_degradation(lane):
    """absence is not contamination: removing a round report entirely degrades
    through the legacy unreadable/mismatch paths, never zero-byte hard-stops
    the whole validator with a closure label."""
    report = lane / "evidence/iteration2-real-bundles/round2/report.training.json"
    report.unlink()
    result = subprocess.run(
        [sys.executable, str(REPO / "scripts/validate_adoption_noise_longitudinal.py"),
         str(lane), str(lane / "metrics/adoption-noise-longitudinal/v0.json")],
        capture_output=True, text=True, timeout=120, check=False,
    )
    out = json.loads(result.stdout)
    assert out["outcome"] == "not_established"
    assert not any("symlink" in p or "not a regular file" in p for p in out["problems"])


def test_cli_clean_lane_byte_exact(lane):
    for script, args in (
        ("validate_measurement_series_index.py", [str(lane / "series/measurement-series-index/v0.json")]),
        ("validate_adoption_noise_longitudinal.py", [str(lane), str(lane / "metrics/adoption-noise-longitudinal/v0.json")]),
        ("validate_spec_exit_metrics.py", [str(lane), str(lane / "metrics/spec-exit-metrics/v0.json")]),
    ):
        result = subprocess.run(
            [sys.executable, str(REPO / "scripts" / script), *args],
            capture_output=True, text=True, cwd=lane, timeout=120, check=False,
        )
        out = json.loads(result.stdout)
        assert out["outcome"] == "verified", (script, out["problems"][:3])


def test_msi_nested_prompt_child_symlink_empty_still_fails(lane):
    """#415 blocking-1 reviewer repro: a nested prompt child dir symlinked to an
    EMPTY outside directory — glob finds nothing new, so per-entry closure can
    never fire. Only the recursive no-follow whole-tree gate closes this."""
    prompts = lane / "evidence/iteration2-real-bundles/round3/generation/prompts"
    child = min(x for x in prompts.iterdir() if x.is_dir())
    backup = lane / "real-child-backup"
    shutil.move(str(child), str(backup))
    victim = lane / "empty-outside-prompt-victim"
    victim.mkdir()
    child.symlink_to(victim, target_is_directory=True)
    doc = json.loads((lane / "series/measurement-series-index/v0.json").read_text())
    problems = []
    msi.deep_rounds15(lane, doc, problems, {})
    assert any("symlink" in p for p in problems), f"nested empty symlink not closed: {problems[:4]}"
    result = subprocess.run(
        [sys.executable, str(REPO / "scripts/validate_measurement_series_index.py"),
         str(lane / "series/measurement-series-index/v0.json")],
        capture_output=True, text=True, cwd=lane, timeout=120, check=False,
    )
    out = json.loads(result.stdout)
    assert out["outcome"] == "not_established"
    assert any("symlink" in p for p in out["problems"])


def test_msi_nested_prompt_glob_never_enumerates_victim(lane):
    """#415 blocking-1 glob repro: an injected file inside the symlinked victim
    tree must never even be enumerated — the boundary is crossed at listing
    time, before per-file closure could ever run."""
    prompts = lane / "evidence/iteration2-real-bundles/round3/generation/prompts"
    child = min(x for x in prompts.iterdir() if x.is_dir())
    backup = lane / "real-child-backup2"
    shutil.move(str(child), str(backup))
    victim = lane / "outside-prompt-victim"
    victim.mkdir()
    (victim / "injected.txt").write_text("defect-agnostic strengthening principles: INJECTED\n")
    child.symlink_to(victim, target_is_directory=True)
    doc = json.loads((lane / "series/measurement-series-index/v0.json").read_text())
    problems = []
    msi.deep_rounds15(lane, doc, problems, {})
    assert any("symlink" in p for p in problems)
    # the injected guidance line must not appear in any recompute artifact —
    # uniformity failure here is the containment-driven degradation, not injection
    assert not any("INJECTED" in p for p in problems)


def test_anl_backfill_artifact_symlink_zero_read(lane):
    """#415 blocking-2 reviewer repro: the fixed backfill artifact path symlinked
    to a byte-identical outside victim — victim bytes read zero times even
    though the callee treats its artifact argument as trusted input."""
    target = lane / "evidence/semantic-copy-round6-byte-copy-backfill/v0.json"
    victim = lane / "outside-backfill-victim.json"
    victim.write_bytes(target.read_bytes())
    original = victim.read_bytes()
    target.unlink()
    target.symlink_to(victim)
    victim_reads = []
    orig_bytes = Path.read_bytes
    orig_text = Path.read_text
    vr = victim.resolve()

    def spy_bytes(self, *a, **k):
        if Path(self).resolve() == vr:
            victim_reads.append(str(self))
        return orig_bytes(self, *a, **k)

    def spy_text(self, *a, **k):
        if Path(self).resolve() == vr:
            victim_reads.append(str(self))
        return orig_text(self, *a, **k)

    Path.read_bytes = spy_bytes
    Path.read_text = spy_text
    try:
        sys.path.insert(0, str(REPO / "scripts"))
        import validate_adoption_noise_longitudinal as anl
        result = anl.validate(lane, lane / "metrics/adoption-noise-longitudinal/v0.json")
    finally:
        Path.read_bytes = orig_bytes
        Path.read_text = orig_text
    assert victim_reads == [], f"backfill victim read through fixed artifact path: {victim_reads}"
    assert result["outcome"] == "not_established"
    assert any("symlink" in p for p in result["problems"])
    assert victim.read_bytes() == original
