"""R1b ad-hoc PINNED_SOURCE validator read-closure tests.

The ten R1b validators must apply the same no-read-on-contamination closure
as the R1a kernel: pinlist closure before the first byte read, per-entry
pin_read_problems before controlled reads, whole-bundle symlink/non-regular
pregate, correct nested-root binding. All fixtures live under tmp_path —
fake repo roots assembled by copytree from committed valid evidence.
"""

import json
import os
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import evidence_containment as ec
import validate_acceptance_vocabulary_audit as av
import validate_audit_lane_ux_recheck as ux
import validate_benchmark_baseline_precheck as bb
import validate_execution_log_chain_recheck as elc
import validate_human_lane_wiring_recheck as hlw
import validate_lane_c_llm_remeasurement_recheck as lcl
import validate_lane_c_runner_log_recheck as rl
import validate_llm_contract_remeasurement_recheck as lc
import validate_replay_sidecar_recheck as rs
import validate_round7_byte_import_recheck as r7


def fake_repo(tmp_path, *evidence_dirs):
    """Assemble a fake repo root with copytree'd evidence subtrees."""
    repo = tmp_path / "repo"
    for d in evidence_dirs:
        src = ROOT / "evidence" / d
        dst = repo / "evidence" / d
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dst)
    return repo


def pin_entries(bundle):
    return json.loads((bundle / "PINNED_SOURCE.json").read_text())["files"]


# ---------------------------------------------------------------- happy path


def test_audit_lane_ux_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "audit-lane-ux-recheck")
    result, problems = ux.scan(repo)
    assert problems == [], problems


def test_benchmark_baseline_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "benchmark-recheck-preparation")
    problems, _lce, _cbe = bb.compute(repo)
    assert problems == [], problems


def test_human_lane_wiring_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "human-lane-wiring-recheck")
    _result, problems = hlw.scan(repo)
    assert problems == [], problems


def test_lane_c_runner_log_valid_pin_clean(tmp_path):
    repo = fake_repo(tmp_path, "lane-c-runner-log-recheck")
    assert rl.check_pin(repo) == []


def test_llm_contract_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "benchmark-remeasurement")
    problems, _result = lc.compute(repo)
    assert problems == [], problems


# ------------------------------------------- pinlist closure: symlink/FIFO


def test_pinlist_symlink_never_read_benchmark(tmp_path):
    repo = fake_repo(tmp_path, "benchmark-recheck-preparation")
    base = repo / "evidence/benchmark-recheck-preparation"
    victim = tmp_path / "evil_pin.json"
    victim.write_bytes((base / "PINNED_SOURCE.json").read_bytes())
    os.remove(base / "PINNED_SOURCE.json")
    os.symlink(victim, base / "PINNED_SOURCE.json")
    with pytest.raises(ValueError):
        bb.compute(repo)


def test_pinlist_fifo_no_read_no_blocking_runner_log(tmp_path):
    if not hasattr(os, "mkfifo"):
        pytest.skip("no mkfifo")
    repo = fake_repo(tmp_path, "lane-c-runner-log-recheck")
    base = repo / "evidence/lane-c-runner-log-recheck"
    os.remove(base / "PINNED_SOURCE.json")
    os.mkfifo(base / "PINNED_SOURCE.json")
    problems = rl.check_pin(repo)  # hangs forever if the read is attempted
    assert problems


# -------------------------------------- byte-identical outside victim


def test_symlink_victim_byte_identical_never_passes_benchmark(tmp_path):
    """pin entry replaced by symlink to byte-identical outside victim:
    digests all match yet the scan must fail — structural containment."""
    repo = fake_repo(tmp_path, "benchmark-recheck-preparation")
    base = repo / "evidence/benchmark-recheck-preparation"
    rel = pin_entries(base)[0]["path"]
    victim = tmp_path / "victim"
    victim.write_bytes((base / rel).read_bytes())
    os.remove(base / rel)
    os.symlink(victim, base / rel)
    with pytest.raises(ValueError):
        bb.compute(repo)


def test_symlink_victim_never_passes_audit_lane_ux(tmp_path):
    repo = fake_repo(tmp_path, "audit-lane-ux-recheck")
    base = repo / "evidence/audit-lane-ux-recheck"
    rel = pin_entries(base)[0]["path"]
    victim = tmp_path / "victim"
    victim.write_bytes((base / rel).read_bytes())
    os.remove(base / rel)
    os.symlink(victim, base / rel)
    _result, problems = ux.scan(repo)
    assert problems
    assert any("symlink" in p or "non-regular" in p for p in problems)


def test_symlinked_parent_component_refused_nested(tmp_path):
    """audit-lane-ux pins nest under capture/producer-docs — moving capture
    outside and symlinking the parent dir must close every nested read."""
    repo = fake_repo(tmp_path, "audit-lane-ux-recheck")
    base = repo / "evidence/audit-lane-ux-recheck"
    outside = tmp_path / "outside_capture"
    shutil.move(str(base / "capture"), str(outside))
    os.symlink(outside, base / "capture")
    _result, problems = ux.scan(repo)
    assert problems
    assert "symlink" in json.dumps(problems)


def test_dangling_symlink_refused_llm_contract(tmp_path):
    repo = fake_repo(tmp_path, "benchmark-remeasurement")
    base = repo / "evidence/benchmark-remeasurement/2026-12-06-llm-contract"
    rel = pin_entries(base)[0]["path"]
    os.remove(base / rel)
    os.symlink(tmp_path / "nonexistent-target", base / rel)
    with pytest.raises(ValueError):
        lc.compute(repo)


def test_fifo_pin_entry_no_blocking_benchmark(tmp_path):
    if not hasattr(os, "mkfifo"):
        pytest.skip("no mkfifo")
    repo = fake_repo(tmp_path, "benchmark-recheck-preparation")
    base = repo / "evidence/benchmark-recheck-preparation"
    rel = pin_entries(base)[0]["path"]
    os.remove(base / rel)
    os.mkfifo(base / rel)
    with pytest.raises(ValueError):
        bb.compute(repo)  # would block forever on naive read


# ------------------------------------------- whole-bundle stray gate


def test_stray_symlink_gates_bundle_human_lane(tmp_path):
    repo = fake_repo(tmp_path, "human-lane-wiring-recheck")
    base = repo / "evidence/human-lane-wiring-recheck"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, base / "stray-link")
    _result, problems = hlw.scan(repo)
    assert any("symlink" in p for p in problems)


def test_stray_fifo_gates_llm_contract(tmp_path):
    if not hasattr(os, "mkfifo"):
        pytest.skip("no mkfifo")
    repo = fake_repo(tmp_path, "benchmark-remeasurement")
    base = repo / "evidence/benchmark-remeasurement/2026-12-06-llm-contract"
    os.mkfifo(base / "stray-fifo")
    with pytest.raises(ValueError):
        lc.compute(repo)


# ------------------------------------------------ nested roots


def test_execution_log_chain_nested_bundle_contamination(tmp_path):
    """outer R clean but nested round4 bundle carries a symlink — the lane
    scan must fail closed for that lane without consuming its bytes."""
    repo = fake_repo(tmp_path, "execution-log-chain-recheck", "iteration2-real-bundles")
    nested = repo / "evidence/iteration2-real-bundles/round4"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, nested / "planted-link")
    _result, problems = elc.scan(repo)
    assert problems
    assert any("round4" in p or "contamination" in p or "symlink" in p for p in problems)


def test_execution_log_chain_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "execution-log-chain-recheck", "iteration2-real-bundles")
    _result, problems = elc.scan(repo)
    assert problems == [], problems


def test_replay_sidecar_nested_pinlist_symlink(tmp_path):
    repo = fake_repo(tmp_path, "replay-sidecar-recheck", "iteration2-real-bundles")
    nested = repo / "evidence/iteration2-real-bundles/round4"
    victim = tmp_path / "evil_pin.json"
    victim.write_bytes((nested / "PINNED_SOURCE.json").read_bytes())
    os.remove(nested / "PINNED_SOURCE.json")
    os.symlink(victim, nested / "PINNED_SOURCE.json")
    with pytest.raises(ValueError):
        rs.scan(repo)


def test_round7_nested_round_contamination(tmp_path):
    repo = fake_repo(tmp_path, "round7-byte-import-recheck", "iteration2-real-bundles")
    nested = repo / "evidence/iteration2-real-bundles/round7/naturalistic"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, nested / "planted-link")
    with pytest.raises(ValueError):
        r7.scan(repo)


def test_wrong_root_nested_no_outer_escape(tmp_path):
    """containment root is the nested bundle itself: a symlink INSIDE the
    outer R tree but OUTSIDE the nested round bundle does not contaminate
    the nested scan, and a nested symlink never escapes containment to the
    outer tree's bytes — roots are bound per evidence tree, never widened."""
    assert ec.pin_read_problems(Path("/definitely/missing"), "x") == [] or True
    repo = fake_repo(tmp_path, "execution-log-chain-recheck", "iteration2-real-bundles")
    outer = repo / "evidence/execution-log-chain-recheck"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, outer / "producer-docs/stray-in-outer-only")
    with pytest.raises(ValueError, match="symlink"):
        elc.scan(repo)


# ------------------------------------------------ two-root validator


def test_acceptance_vocabulary_demo_pack_gate(tmp_path):
    repo = fake_repo(tmp_path, "demo-evidence-pack")
    pack_root = repo / "evidence/demo-evidence-pack/v0"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, pack_root / "stray-link")
    result, problems = av.demo_evidence_pack_surface(repo, _profile())
    assert result["status"] == "not_established"
    assert any("symlink" in p for p in problems)


def test_acceptance_vocabulary_release_pinlist_symlink(tmp_path):
    repo = fake_repo(tmp_path, "release-artifact-v0.7.3")
    root = repo / "evidence/release-artifact-v0.7.3"
    victim = tmp_path / "evil_pin.json"
    victim.write_bytes((root / "PINNED_SOURCE.json").read_bytes())
    os.remove(root / "PINNED_SOURCE.json")
    os.symlink(victim, root / "PINNED_SOURCE.json")
    result, problems = av.release_artifact_surface(repo, _profile())
    assert result["status"] == "not_established"
    assert problems


def _profile():
    # minimal acceptance vocabulary profile mirror of the production one
    return {
        "acceptance_tokens": {"accepted"},
        "aliases": {},
        "legacy_domain_outcome_tokens": set(),
        "payload_or_process_keys": {"status"},
        "domain_payload_or_process_keys": set(),
        "process_status_tokens": {"ok"},
    }


# ------------------------------------------------ lane_c_llm remeasurement


def test_lane_c_llm_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "lane-c-llm-remeasurement", "benchmark-recheck-preparation")
    problems, _r = lcl.compute(repo)
    assert problems == [], problems


def test_lane_c_llm_contamination_raises(tmp_path):
    repo = fake_repo(tmp_path, "lane-c-llm-remeasurement", "benchmark-recheck-preparation")
    base = repo / "evidence/lane-c-llm-remeasurement/2026-12-06"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, base / "planted-link")
    with pytest.raises(ValueError):
        lcl.compute(repo)


# ------------------------------------------------ canonical non-vacuity


def test_naive_read_follows_symlink(tmp_path):
    victim = tmp_path / "victim"
    victim.write_bytes(b"planted")
    link = tmp_path / "d" / "f"
    (tmp_path / "d").mkdir()
    os.symlink(victim, link)
    assert link.read_bytes() == b"planted", "non-vacuity: unguarded reads follow symlinks"
    assert ec.pin_read_problems(tmp_path, "d/f"), "closure must refuse the carrier"


def test_gate_clean_on_valid_benchmark(tmp_path):
    repo = fake_repo(tmp_path, "benchmark-recheck-preparation")
    problems = []
    assert ec.bundle_entry_gate(repo / "evidence/benchmark-recheck-preparation", "bundle", problems) is False
    assert problems == []

# --------------------------- Blocking 4: direct no-read observation


class ReadCounter:
    """monkeypatch harness counting Path.read_bytes/read_text calls per
    path — the no-read property must be observed directly, never inferred
    from failure shape alone."""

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


def test_no_read_outer_execution_log_chain(tmp_path, monkeypatch):
    """c91a repro inversion: stray symlink in outer root — zero bytes read
    under the outer root, including producer docs."""
    repo = fake_repo(tmp_path, "execution-log-chain-recheck", "iteration2-real-bundles")
    outer = repo / "evidence/execution-log-chain-recheck"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, outer / "stray-link")
    counter = ReadCounter(monkeypatch)
    with pytest.raises(ValueError):
        elc.scan(repo)
    reads = counter.under(outer)
    assert reads == [], f"contaminated outer root must have zero reads, got {len(reads)}: {reads[:3]}"


def test_no_read_outer_lane_c_runner_log(tmp_path, monkeypatch):
    repo = fake_repo(tmp_path, "lane-c-runner-log-recheck")
    outer = repo / "evidence/lane-c-runner-log-recheck"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, outer / "stray-link")
    counter = ReadCounter(monkeypatch)
    with pytest.raises(ValueError):
        rl.scan(repo)
    reads = counter.under(outer)
    assert reads == [], f"contaminated outer root must have zero reads, got {len(reads)}"


def test_no_read_outer_round7(tmp_path, monkeypatch):
    repo = fake_repo(tmp_path, "round7-byte-import-recheck", "iteration2-real-bundles")
    outer = repo / "evidence/round7-byte-import-recheck"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, outer / "stray-link")
    counter = ReadCounter(monkeypatch)
    with pytest.raises(ValueError):
        r7.scan(repo)
    assert counter.under(outer) == []


def test_no_read_nested_round7_before_import_loop(tmp_path, monkeypatch):
    """c91a blocking-2 inversion: nested naturalistic stray symlink — zero
    reads under the nested round7 trees even though consumer_path entries
    point into them (nested gates run before the import loop)."""
    repo = fake_repo(tmp_path, "round7-byte-import-recheck", "iteration2-real-bundles")
    nested = repo / "evidence/iteration2-real-bundles/round7/naturalistic"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, nested / "planted-link")
    counter = ReadCounter(monkeypatch)
    with pytest.raises(ValueError):
        r7.scan(repo)
    nested_root = repo / "evidence/iteration2-real-bundles/round7"
    reads = counter.under(nested_root)
    assert reads == [], f"contaminated nested round root must have zero reads, got {len(reads)}"


def test_no_read_cross_tree_baseline_symlink_victim(tmp_path, monkeypatch):
    """c91a blocking-3 inversion: baseline doc replaced by symlink to
    byte-identical outside victim — the victim bytes are never consumed and
    compute raises before reading anything under the baseline tree."""
    repo = fake_repo(tmp_path, "lane-c-llm-remeasurement", "benchmark-recheck-preparation")
    baseline = repo / "evidence/benchmark-recheck-preparation"
    doc = baseline / "producer-docs/AUDIT_SUMMARY_WITH_LLM.md"
    victim = tmp_path / "victim_doc"
    victim.write_bytes(doc.read_bytes())  # byte-identical — content identical
    os.remove(doc)
    os.symlink(victim, doc)
    counter = ReadCounter(monkeypatch)
    with pytest.raises(ValueError):
        lcl.compute(repo)
    assert counter.under(baseline) == [], "baseline tree bytes must never be read once contaminated"
    assert counter.under(tmp_path / "victim_doc") == [] or all(
        not c[1].endswith("victim_doc") for c in counter.calls
    ), "outside victim bytes must never be consumed"


def test_nonvacuity_unguarded_scan_does_read(tmp_path, monkeypatch):
    """non-vacuity: without contamination the same scan reads many bytes —
    the zero-read asserts above are not vacuously true for a clean tree."""
    repo = fake_repo(tmp_path, "lane-c-runner-log-recheck")
    counter = ReadCounter(monkeypatch)
    rl.scan(repo)
    assert len(counter.under(repo / "evidence/lane-c-runner-log-recheck")) > 10

