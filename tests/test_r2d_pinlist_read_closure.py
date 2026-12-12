"""R2d CONSUMER_PINLIST family read-closure tests — final batch of four.

Fixes the canonical closures on noise_remeasurement (producer-docs entry
root), prompt_strengthening (tree-root pinlist + producer subtree), and the
two flat validators. Kept compact per batch guidance — representative
coverage without excess duplication of r2a/r2b/r2c matrix tests.
"""

import os
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_noise_remeasurement_recheck as noise
import validate_prompt_strengthening_recheck as strengthening
import validate_provider_fail_closed_recheck as provider
import validate_readiness_evidence_recheck as readiness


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


def test_noise_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "noise-remeasurement-recheck")
    problems, _r = noise.compute(repo)
    assert problems == [], problems


def test_strengthening_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "prompt-strengthening-recheck")
    problems, _r = strengthening.compute(repo)
    assert problems == [], problems


def test_provider_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "provider-fail-closed-recheck")
    problems, _r = provider.compute(repo)
    assert problems == [], problems


def test_readiness_valid_passes(tmp_path):
    repo = fake_repo(tmp_path, "readiness-evidence-recheck")
    problems, _r = readiness.compute(repo)
    assert problems == [], problems


# ------------------------------------------- victim / zero-read / nonvacuity


def test_provider_byte_identical_victim_never_passes(tmp_path):
    repo = fake_repo(tmp_path, "provider-fail-closed-recheck")
    base = repo / "evidence/provider-fail-closed-recheck"
    target = base / "artifact-hashes.json"
    victim = tmp_path / "victim"
    victim.write_bytes(target.read_bytes())  # byte-identical
    os.remove(target)
    os.symlink(victim, target)
    with pytest.raises(ValueError, match="contamination|symlink"):
        provider.compute(repo)


def test_provider_contamination_zero_read(tmp_path, monkeypatch):
    repo = fake_repo(tmp_path, "provider-fail-closed-recheck")
    base = repo / "evidence/provider-fail-closed-recheck"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, base / "stray")
    counter = ReadCounter(monkeypatch)
    with pytest.raises(ValueError):
        provider.compute(repo)
    assert counter.under(base) == []


def test_provider_clean_nonvacuity(tmp_path, monkeypatch):
    repo = fake_repo(tmp_path, "provider-fail-closed-recheck")
    counter = ReadCounter(monkeypatch)
    provider.compute(repo)
    assert len(counter.under(repo / "evidence/provider-fail-closed-recheck")) > 5


def test_noise_producer_docs_victim_zero_read(tmp_path, monkeypatch):
    """noise entries resolve under producer-docs — a byte-identical victim
    symlink on a pinned producer doc gates the whole tree before any read."""
    repo = fake_repo(tmp_path, "noise-remeasurement-recheck")
    base = repo / "evidence/noise-remeasurement-recheck"
    docs = base / "producer-docs"
    any_doc = next(docs.glob("*.md"))
    victim = tmp_path / "victim"
    victim.write_bytes(any_doc.read_bytes())  # byte-identical
    os.remove(any_doc)
    os.symlink(victim, any_doc)
    counter = ReadCounter(monkeypatch)
    with pytest.raises(ValueError, match="contamination|symlink"):
        noise.compute(repo)
    assert counter.under(base) == []


# ----------------------------------------------------------- pinlist closure


def test_pinlist_symlink_never_read(tmp_path):
    repo = fake_repo(tmp_path, "readiness-evidence-recheck")
    base = repo / "evidence/readiness-evidence-recheck"
    victim = tmp_path / "evil"
    victim.write_bytes((base / "CONSUMER_PINLIST.sha256").read_bytes())
    os.remove(base / "CONSUMER_PINLIST.sha256")
    os.symlink(victim, base / "CONSUMER_PINLIST.sha256")
    with pytest.raises(ValueError):
        readiness.compute(repo)


def test_pinlist_fifo_no_blocking(tmp_path):
    if not hasattr(os, "mkfifo"):
        pytest.skip("no mkfifo")
    repo = fake_repo(tmp_path, "readiness-evidence-recheck")
    base = repo / "evidence/readiness-evidence-recheck"
    os.remove(base / "CONSUMER_PINLIST.sha256")
    os.mkfifo(base / "CONSUMER_PINLIST.sha256")
    with pytest.raises(ValueError):
        readiness.compute(repo)


def test_duplicate_entry_detected(tmp_path):
    repo = fake_repo(tmp_path, "readiness-evidence-recheck")
    base = repo / "evidence/readiness-evidence-recheck"
    pinlist = base / "CONSUMER_PINLIST.sha256"
    lines = pinlist.read_text().splitlines()
    pinlist.write_text("\n".join([lines[0], lines[0]] + lines[1:]) + "\n")
    problems, _r = readiness.compute(repo)
    assert any("duplicate" in p for p in problems), problems


def test_fileset_drift_detected(tmp_path):
    repo = fake_repo(tmp_path, "provider-fail-closed-recheck")
    base = repo / "evidence/provider-fail-closed-recheck"
    (base / "undeclared.txt").write_text("stray")
    problems, _r = provider.compute(repo)
    assert any("file set mismatch" in p for p in problems)


def test_dangling_symlink_pin_entry(tmp_path):
    repo = fake_repo(tmp_path, "provider-fail-closed-recheck")
    base = repo / "evidence/provider-fail-closed-recheck"
    target = base / "artifact-hashes.json"
    os.remove(target)
    os.symlink(tmp_path / "nonexistent", target)
    with pytest.raises(ValueError):
        provider.compute(repo)


def test_strengthening_tree_root_pinlist_binding(tmp_path):
    """prompt-strengthening: pinlist lives at the tree root outside the
    producer entry root — contamination anywhere in the tree (incl. the
    pinlist's own level) gates before any byte read."""
    repo = fake_repo(tmp_path, "prompt-strengthening-recheck")
    tree = repo / "evidence/prompt-strengthening-recheck"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, tree / "stray-at-tree-root")
    counter_key = tree
    orig_rb = Path.read_bytes
    calls = []

    def spy(self_path, *a, **k):
        calls.append(str(self_path))
        return orig_rb(self_path, *a, **k)

    import pytest as _pt
    with _pt.MonkeyPatch.context() as mp:
        mp.setattr(Path, "read_bytes", spy)
        with pytest.raises(ValueError, match="contamination|symlink"):
            strengthening.compute(repo)
    assert [c for c in calls if c.startswith(str(counter_key))] == []


# ------------------------------------------------ closed root shape (R2d fix)


def test_noise_root_stray_rejected(tmp_path):
    repo = fake_repo(tmp_path, "noise-remeasurement-recheck")
    base = repo / "evidence/noise-remeasurement-recheck"
    (base / "stray-root.txt").write_text("stray")
    problems, _r = noise.compute(repo)
    assert any("stray entry outside the closed root shape" in p for p in problems), problems


def test_noise_producer_docs_stray_rejected(tmp_path):
    repo = fake_repo(tmp_path, "noise-remeasurement-recheck")
    base = repo / "evidence/noise-remeasurement-recheck/producer-docs"
    (base / "stray.txt").write_text("stray")
    problems, _r = noise.compute(repo)
    assert any("file set mismatch" in p for p in problems), problems


def test_noise_nested_audit_json_rejected(tmp_path):
    """The current vendored tree contains no unpinned nested audit.json —
    one appearing later is closed-set drift, never a legitimate artifact."""
    repo = fake_repo(tmp_path, "noise-remeasurement-recheck")
    nested = repo / "evidence/noise-remeasurement-recheck/producer-docs/nested"
    nested.mkdir()
    (nested / "audit.json").write_text("{}")
    problems, _r = noise.compute(repo)
    assert any("file set mismatch" in p for p in problems), problems


def test_noise_root_symlink_stray_hard_stop(tmp_path):
    repo = fake_repo(tmp_path, "noise-remeasurement-recheck")
    base = repo / "evidence/noise-remeasurement-recheck"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, base / "stray-symlink")
    with pytest.raises(ValueError, match="contamination|symlink"):
        noise.compute(repo)


def test_strengthening_root_stray_rejected(tmp_path):
    repo = fake_repo(tmp_path, "prompt-strengthening-recheck")
    tree = repo / "evidence/prompt-strengthening-recheck"
    (tree / "stray-root.txt").write_text("stray")
    problems, _r = strengthening.compute(repo)
    assert any("stray entry outside the closed root shape" in p for p in problems), problems


def test_strengthening_producer_stray_rejected(tmp_path):
    """Contrast case: a stray inside producer/ is caught by the pinlist
    fileset closure, while the tree-root stray above needs the shape
    assertion — both must fail closed."""
    repo = fake_repo(tmp_path, "prompt-strengthening-recheck")
    (repo / "evidence/prompt-strengthening-recheck/producer/stray.txt").write_text("stray")
    problems, _r = strengthening.compute(repo)
    assert any("file set mismatch" in p for p in problems), problems


def test_strengthening_root_symlink_stray_hard_stop(tmp_path):
    repo = fake_repo(tmp_path, "prompt-strengthening-recheck")
    tree = repo / "evidence/prompt-strengthening-recheck"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, tree / "stray-symlink")
    with pytest.raises(ValueError, match="contamination|symlink"):
        strengthening.compute(repo)


def test_shape_closure_exact_both_directions(tmp_path):
    """Shape closure is exact in both directions: a missing required entry
    is as much a shape violation as a stray (helper-level, since a missing
    producer-docs makes the vendored evidence unreadable regardless)."""
    import evidence_containment as ec
    root = tmp_path / "tree"
    root.mkdir()
    (root / "CONSUMER_PINLIST.sha256").write_text("x")
    missing = ec.root_shape_problems(root, {"CONSUMER_PINLIST.sha256"}, {"producer-docs"}, label="t")
    assert any("required entry missing" in p for p in missing), missing
    (root / "producer-docs").mkdir()
    assert ec.root_shape_problems(root, {"CONSUMER_PINLIST.sha256"}, {"producer-docs"}, label="t") == []
    (root / "extra").write_text("x")
    stray = ec.root_shape_problems(root, {"CONSUMER_PINLIST.sha256"}, {"producer-docs"}, label="t")
    assert any("stray entry outside the closed root shape" in p for p in stray), stray


# ------------------------------------ dynamic path carrier closure (R2d fix2)


def _repin(pinlist_path, rel, new_bytes):
    """Coherently re-pin one file's mutated bytes inside the pinlist —
    simulates a producer-side attacker who controls both the artifact and
    its pin entry."""
    import hashlib as _hl
    h = _hl.sha256(new_bytes).hexdigest()
    lines = pinlist_path.read_text().splitlines()
    out = []
    for line in lines:
        parts = line.split(maxsplit=2)
        if len(parts) == 3 and parts[2] == rel:
            out.append(f"{h} {len(new_bytes)} {rel}")
        else:
            out.append(line)
    pinlist_path.write_text("\n".join(out) + "\n")


def test_readiness_patch_file_absolute_outside_victim_never_read(tmp_path, monkeypatch):
    """Coherent mutation: patch_file mutated to an absolute outside victim
    path AND patch-index.json re-pinned in the pinlist — the victim bytes
    must never be consumed and validation must not pass."""
    import json as _json
    repo = fake_repo(tmp_path, "readiness-evidence-recheck")
    base = repo / "evidence/readiness-evidence-recheck"
    idx_path = base / "patch-index.json"
    idx = _json.loads(idx_path.read_text())
    original = base / idx["mumei"]["1644"]["patch_file"]
    victim = tmp_path / "victim"
    victim.write_bytes(original.read_bytes())  # byte-identical outside bytes
    idx["mumei"]["1644"]["patch_file"] = str(victim)
    mutated = _json.dumps(idx, indent=2, sort_keys=True).encode() + b"\n"
    idx_path.write_bytes(mutated)
    _repin(base / "CONSUMER_PINLIST.sha256", "patch-index.json", mutated)
    victim_before = victim.read_bytes()
    counter = ReadCounter(monkeypatch)
    problems, _r = readiness.compute(repo)
    assert problems, "coherent outside patch_file carrier must fail closed"
    assert counter.under(tmp_path / "victim") == [] or all(
        not c[1].startswith(str(victim)) for c in counter.calls
    )
    assert victim.read_bytes() == victim_before


def test_readiness_patch_file_traversal_carrier_never_read(tmp_path):
    import json as _json
    repo = fake_repo(tmp_path, "readiness-evidence-recheck")
    base = repo / "evidence/readiness-evidence-recheck"
    idx_path = base / "patch-index.json"
    idx = _json.loads(idx_path.read_text())
    idx["mumei"]["1644"]["patch_file"] = "../../../outside.txt"
    mutated = _json.dumps(idx, indent=2, sort_keys=True).encode() + b"\n"
    idx_path.write_bytes(mutated)
    _repin(base / "CONSUMER_PINLIST.sha256", "patch-index.json", mutated)
    problems, _r = readiness.compute(repo)
    assert any("relpath" in p or "pin read" in p for p in problems), problems


def test_provider_manifest_outside_key_never_read(tmp_path, monkeypatch):
    """Coherent mutation: manifest gains a '../../../outside.txt' key whose
    digest matches outside victim bytes, manifest re-pinned — the outside
    bytes must never be read even though the entry-set mismatch is only
    detected logically afterwards."""
    import json as _json
    repo = fake_repo(tmp_path, "provider-fail-closed-recheck")
    base = repo / "evidence/provider-fail-closed-recheck"
    man_path = base / "artifact-hashes.json"
    man = _json.loads(man_path.read_bytes())
    victim = tmp_path / "outside.txt"
    victim.write_bytes(b"outside victim bytes")
    import hashlib as _hl
    man["../../../outside.txt"] = {
        "sha256": _hl.sha256(b"outside victim bytes").hexdigest(),
        "bytes": len(b"outside victim bytes"),
    }
    mutated = _json.dumps(man, indent=2, sort_keys=True).encode() + b"\n"
    man_path.write_bytes(mutated)
    _repin(base / "CONSUMER_PINLIST.sha256", "artifact-hashes.json", mutated)
    victim_before = victim.read_bytes()
    counter = ReadCounter(monkeypatch)
    problems, _r = provider.compute(repo)
    assert problems, "coherent outside manifest key must fail closed"
    assert all(not c[1].startswith(str(victim)) for c in counter.calls), [
        c for c in counter.calls if c[1].startswith(str(victim))
    ]
    assert victim.read_bytes() == victim_before


def test_provider_manifest_valid_keys_unaffected(tmp_path):
    """Nonvacuity: the coherent-mutation hardening does not change valid
    evidence behavior — clean copied tree still passes with zero problems."""
    repo = fake_repo(tmp_path, "provider-fail-closed-recheck")
    problems, _r = provider.compute(repo)
    assert problems == [], problems
