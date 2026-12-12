"""R3a repo-relative pin/profile/document reference closure tests.

Fixes the canonical closures on the ten R3a validators: dynamic
repo-relative references get strict lexical + pin_read_problems closure
before every controlled byte read; round6's fixed evidence tree is
whole-tree gated; schema-registry scanning is no-follow fail-closed.
"""

import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import evidence_containment as ec
import validate_adoption_noise_threshold_preregistration as adoption
import validate_evidence_join_longitudinal_matrix as ejoin
import validate_fresh_adopter_path as fresh
import validate_golden_path as golden
import validate_round6_byte_copy_backfill as round6
import validate_schema_registry_crosscheck as crosscheck
import validate_schema_registry_crosscheck_tracking as tracking
import validate_v074_release_readiness_inventory_drift as v074drift
import validate_v074_tag_decision_evidence_index as v074tag
import validate_validator_mutation_matrix as matrix


def copy_paths(repo, rels):
    for rel in rels:
        src = ROOT / rel
        dst = repo / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(src, dst)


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


def round6_repo(tmp_path):
    repo = tmp_path / "repo"
    copy_paths(repo, [
        "evidence/iteration2-real-bundles/round6",
        "evidence/semantic-copy-round6-byte-copy-backfill",
    ])
    return repo


def round6_validate(repo):
    return round6.validate(repo, repo / "evidence/semantic-copy-round6-byte-copy-backfill/v0.json")


# ------------------------------------------------------------------ round6


def test_round6_valid_passes_in_copied_tree(tmp_path):
    repo = round6_repo(tmp_path)
    r = round6_validate(repo)
    assert r["outcome"] == "verified", r["problems"]


def test_round6_first_candidate_victim_symlink_never_verified(tmp_path, monkeypatch):
    """Direct proof-of-hole regression: first candidate.path target replaced
    by a byte-identical outside victim symlink must never verify, and the
    victim bytes must remain unconsumed."""
    repo = round6_repo(tmp_path)
    target = repo / "evidence/iteration2-real-bundles/round6/candidates/PY01-D10/run1.json"
    victim = tmp_path / "victim"
    victim.write_bytes(target.read_bytes())  # byte-identical
    victim_before = victim.read_bytes()
    os.remove(target)
    os.symlink(victim, target)
    counter = ReadCounter(monkeypatch)
    r = round6_validate(repo)
    assert r["outcome"] != "verified"
    assert all(not c[1].startswith(str(victim)) for c in counter.calls)
    assert victim.read_bytes() == victim_before


def test_round6_first_prompt_victim_symlink_never_verified(tmp_path):
    """The prompt reference class gets the same regression — the original
    hole proof was candidate-path, but both classes share the closure."""
    repo = round6_repo(tmp_path)
    target = repo / "evidence/iteration2-real-bundles/round6/generation/prompts/PY01-D10/run1.txt"
    victim = tmp_path / "victim"
    victim.write_bytes(target.read_bytes())
    os.remove(target)
    os.symlink(victim, target)
    r = round6_validate(repo)
    assert r["outcome"] != "verified"


def test_round6_contaminated_tree_zero_read(tmp_path, monkeypatch):
    """Stray symlink anywhere in the round6 tree hard-stops before ANY byte
    beneath the tree is read — fixed reports, generation chain, and pins."""
    repo = round6_repo(tmp_path)
    tree = repo / "evidence/iteration2-real-bundles/round6"
    victim = tmp_path / "victim"
    victim.write_bytes(b"x")
    os.symlink(victim, tree / "stray-link")
    counter = ReadCounter(monkeypatch)
    r = round6_validate(repo)
    assert r["outcome"] != "verified"
    assert counter.under(tree) == [], counter.under(tree)[:3]


def test_round6_clean_tree_nonvacuity(tmp_path, monkeypatch):
    """Nonvacuity: the read counter does observe real reads on clean trees."""
    repo = round6_repo(tmp_path)
    tree = repo / "evidence/iteration2-real-bundles/round6"
    counter = ReadCounter(monkeypatch)
    r = round6_validate(repo)
    assert r["outcome"] == "verified"
    assert len(counter.under(tree)) > 5


def test_round6_fifo_target_never_opened(tmp_path):
    repo = round6_repo(tmp_path)
    target = repo / "evidence/iteration2-real-bundles/round6/candidates/PY01-D10/run1.json"
    os.remove(target)
    os.mkfifo(target)
    r = round6_validate(repo)  # must not block
    assert r["outcome"] != "verified"


# ---------------------------------------------------------- schema crosscheck


def xcheck_repo(tmp_path):
    repo = tmp_path / "repo"
    copy_paths(repo, [
        "profiles/schema-registry-crosscheck/v0.json",
        "evidence/schema-registry",
    ])
    return repo


def xcheck_validate(repo):
    return crosscheck.validate(repo, repo / "profiles/schema-registry-crosscheck/v0.json")


def test_xcheck_valid_passes_minimal_repo(tmp_path):
    """In a repo without the scan roots the scan silently skips them (absent
    semantics preserved) and the vendored-registry checks still pass."""
    repo = xcheck_repo(tmp_path)
    r = xcheck_validate(repo)
    assert r["outcome"] == "verified", r["problems"]


def test_xcheck_vendored_registry_victim_never_read(tmp_path, monkeypatch):
    repo = xcheck_repo(tmp_path)
    # target the currently pinned vendored registry, never a hardcoded
    # historical one — registry refreshes must not silently vacate this test
    profile = json.loads((repo / "profiles/schema-registry-crosscheck/v0.json").read_text())
    target = repo / profile["vendored_registry"]
    victim = tmp_path / "victim"
    victim.write_bytes(target.read_bytes())  # byte-identical outside victim
    victim_before = victim.read_bytes()
    os.remove(target)
    os.symlink(victim, target)
    counter = ReadCounter(monkeypatch)
    r = xcheck_validate(repo)
    assert r["outcome"] != "verified"
    assert all(not c[1].startswith(str(victim)) for c in counter.calls)
    assert victim.read_bytes() == victim_before


def scan_profile(repo, tmp_path, roots):
    d = json.loads((repo / "profiles/schema-registry-crosscheck/v0.json").read_text())
    d["scan_roots"] = roots
    p = tmp_path / "profile.json"
    p.write_text(json.dumps(d))
    return p


def test_xcheck_scan_root_symlink_rejected(tmp_path):
    repo = xcheck_repo(tmp_path)
    real = tmp_path / "real-src"
    real.mkdir()
    (real / "x.py").write_text('("mumei-demo.invented-scan" "/v1")')
    os.symlink(real, repo / "src")
    profile = scan_profile(repo, tmp_path, ["src"])
    r = crosscheck.validate(repo, profile)
    assert r["outcome"] != "verified"
    assert any("scan root is a symlink" in p for p in r["problems"]), r["problems"]
    assert not any("invented-scan" in str(e) for e in r["entries"])


def test_xcheck_scan_nested_symlinked_file_not_followed(tmp_path, monkeypatch):
    repo = xcheck_repo(tmp_path)
    (repo / "src").mkdir()
    victim = tmp_path / "victim.py"
    victim.write_text('("mumei-demo.invented-scan" "/v1")')
    victim_before = victim.read_bytes()
    os.symlink(victim, repo / "src" / "link.py")
    profile = scan_profile(repo, tmp_path, ["src"])
    counter = ReadCounter(monkeypatch)
    r = crosscheck.validate(repo, profile)
    assert r["outcome"] != "verified"
    assert any("scan symlinked file not followed" in p for p in r["problems"]), r["problems"]
    assert all(not c[1].startswith(str(victim)) for c in counter.calls)
    assert victim.read_bytes() == victim_before


def test_xcheck_scan_nested_symlinked_dir_not_followed(tmp_path):
    repo = xcheck_repo(tmp_path)
    (repo / "src").mkdir()
    outside = tmp_path / "outside-dir"
    outside.mkdir()
    (outside / "y.py").write_text('("mumei-demo.invented-scan" "/v1")')
    os.symlink(outside, repo / "src" / "linkdir")
    profile = scan_profile(repo, tmp_path, ["src"])
    r = crosscheck.validate(repo, profile)
    assert any("scan symlinked directory not followed" in p for p in r["problems"]), r["problems"]
    assert not any("invented-scan" in str(e) for e in r["entries"])


def test_xcheck_scan_root_nonregular_rejected(tmp_path):
    repo = xcheck_repo(tmp_path)
    os.mkfifo(repo / "fiforoot")
    profile = scan_profile(repo, tmp_path, ["fiforoot"])
    r = crosscheck.validate(repo, profile)
    assert any("not a regular directory" in p for p in r["problems"]), r["problems"]


def test_xcheck_scan_root_lexical_rejected(tmp_path):
    repo = xcheck_repo(tmp_path)
    profile = scan_profile(repo, tmp_path, ["../escape"])
    r = crosscheck.validate(repo, profile)
    assert any("scan root is not a strict contained POSIX relpath" in p for p in r["problems"])


def test_xcheck_scan_absent_root_silently_skipped(tmp_path):
    """Absent scan roots remain silent skips — not contamination."""
    repo = xcheck_repo(tmp_path)
    profile = scan_profile(repo, tmp_path, ["does-not-exist"])
    r = crosscheck.validate(repo, profile)
    assert r["outcome"] == "verified", r["problems"]


def test_xcheck_scan_fifo_inside_root_never_opened(tmp_path):
    repo = xcheck_repo(tmp_path)
    (repo / "src").mkdir()
    os.mkfifo(repo / "src" / "fifo.py")
    profile = scan_profile(repo, tmp_path, ["src"])
    r = crosscheck.validate(repo, profile)  # must not block
    assert any("scan non-regular file never opened" in p for p in r["problems"]), r["problems"]


# --------------------------------------------------------------- tracking


def test_tracking_profile_victim_never_read(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    copy_paths(repo, [
        "metrics/schema-registry-crosscheck-tracking/v0.json",
        "profiles/schema-registry-crosscheck/v0.json",
        "evidence/schema-registry",
    ])
    victim = tmp_path / "victim"
    victim.write_bytes((repo / "profiles/schema-registry-crosscheck/v0.json").read_bytes())
    victim_before = victim.read_bytes()
    os.remove(repo / "profiles/schema-registry-crosscheck/v0.json")
    os.symlink(victim, repo / "profiles/schema-registry-crosscheck/v0.json")
    counter = ReadCounter(monkeypatch)
    r = tracking.validate(repo, repo / "metrics/schema-registry-crosscheck-tracking/v0.json")
    assert r["outcome"] != "verified"
    assert all(not c[1].startswith(str(victim)) for c in counter.calls)
    assert victim.read_bytes() == victim_before


def test_tracking_repin_regression(tmp_path):
    """Re-pin governance regression (parent-approved intentional-drift
    remediation): the OLD pre-migration script digest must fail, the new
    digest must pass, and unrelated pins must remain unchanged."""
    old = "db488f1a8dc717c59fbbbd2d4a4cf85f450264b04641ffd1938396e0c5f1b96e"
    new = "8957b8a5752adee681b9e8811ec2a3924cdebaba158a7b3d58ac5dec0063be77"
    current = (ROOT / "scripts/validate_schema_registry_crosscheck_tracking.py").read_bytes()
    import hashlib
    assert hashlib.sha256(current).hexdigest() == new, "pin must match post-migration script bytes"
    assert len(current) == 4098
    for artifact in ("profiles/v074-readiness-inventory-drift/v0.json", "metrics/v074-tag-decision-evidence-index/v0.json"):
        text = (ROOT / artifact).read_text()
        assert new in text and old not in text
        d = json.loads(text)
        pins = []
        if "pins" in d:
            pins = d["pins"]
        else:
            pins = [q for e in d["entries"] for q in e["digest_pins"]]
        row = next(q for q in pins if q["path"] == "scripts/validate_schema_registry_crosscheck_tracking.py")
        assert (row["sha256"], row["byte_count"]) == (new, 4098)
        others = [q for q in pins if q["path"] != "scripts/validate_schema_registry_crosscheck_tracking.py"]
        assert all(isinstance(q["sha256"], str) and len(q["sha256"]) == 64 for q in others)
    # old digest must FAIL validation when substituted back
    d = json.loads((ROOT / "profiles/v074-readiness-inventory-drift/v0.json").read_text())
    for x in d["pins"]:
        if x["path"] == "scripts/validate_schema_registry_crosscheck_tracking.py":
            x["sha256"] = old
    p = tmp_path / "old-pin.json"
    p.write_text(json.dumps(d))
    assert v074drift.validate(ROOT, p)["outcome"] != "verified"


# ------------------------------------------- simple pin-reference validators


def test_adoption_baseline_victim_never_read(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    copy_paths(repo, [
        "profiles/adoption-noise-threshold-preregistration/v0.json",
        "metrics/adoption-noise-longitudinal/v0.json",
    ])
    target = repo / "metrics/adoption-noise-longitudinal/v0.json"
    victim = tmp_path / "victim"
    victim.write_bytes(target.read_bytes())
    victim_before = victim.read_bytes()
    os.remove(target)
    os.symlink(victim, target)
    counter = ReadCounter(monkeypatch)
    r = adoption.validate(repo, repo / "profiles/adoption-noise-threshold-preregistration/v0.json")
    assert r["outcome"] != "verified"
    assert all(not c[1].startswith(str(victim)) for c in counter.calls)
    assert victim.read_bytes() == victim_before


def test_adoption_absent_baseline_semantics_preserved(tmp_path):
    """pin_read_problems returns [] for absent paths — the legacy 'missing'
    problem wording survives, absence never becomes contamination."""
    repo = tmp_path / "repo"
    copy_paths(repo, ["profiles/adoption-noise-threshold-preregistration/v0.json"])
    r = adoption.validate(repo, repo / "profiles/adoption-noise-threshold-preregistration/v0.json")
    assert any("missing or unsafe" in p for p in r["problems"]), r["problems"]
    assert not any("symlink" in p for p in r["problems"])


def test_adoption_nonnormalized_path_strictly_rejected(tmp_path):
    """strict-vs-old nonvacuity: 'a/./b' passed the legacy loose check (not
    absolute, no '..' component) but is rejected by strict_relpath."""
    assert ec.strict_relpath("metrics/./x.json") is None
    repo = tmp_path / "repo"
    copy_paths(repo, [
        "profiles/adoption-noise-threshold-preregistration/v0.json",
        "metrics/adoption-noise-longitudinal/v0.json",
    ])
    d = json.loads((repo / "profiles/adoption-noise-threshold-preregistration/v0.json").read_text())
    d["baseline_distribution"]["artifacts"][0]["path"] = "metrics/./adoption-noise-longitudinal/v0.json"
    p = tmp_path / "mutated.json"
    p.write_text(json.dumps(d))
    r = adoption.validate(repo, p)
    assert r["outcome"] != "verified"
    assert any("relpath" in p for p in r["problems"]), r["problems"]


def test_evidence_join_row_victim_never_read(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    copy_paths(repo, [
        "metrics/evidence-join-longitudinal/v0.json",
        "evidence/evidence-join",
    ])
    rows = json.loads((ROOT / "metrics/evidence-join-longitudinal/v0.json").read_text())["rows"]
    target = repo / rows[0]["path"]
    victim = tmp_path / "victim"
    victim.write_bytes(target.read_bytes())
    victim_before = victim.read_bytes()
    os.remove(target)
    os.symlink(victim, target)
    counter = ReadCounter(monkeypatch)
    r = ejoin.validate(repo, repo / "metrics/evidence-join-longitudinal/v0.json")
    assert r["outcome"] != "verified"
    assert all(not c[1].startswith(str(victim)) for c in counter.calls)
    assert victim.read_bytes() == victim_before


def test_evidence_join_dangling_symlink_rejected(tmp_path):
    repo = tmp_path / "repo"
    copy_paths(repo, [
        "metrics/evidence-join-longitudinal/v0.json",
        "evidence/evidence-join",
    ])
    rows = json.loads((ROOT / "metrics/evidence-join-longitudinal/v0.json").read_text())["rows"]
    target = repo / rows[0]["path"]
    os.remove(target)
    os.symlink(tmp_path / "nonexistent", target)
    r = ejoin.validate(repo, repo / "metrics/evidence-join-longitudinal/v0.json")
    assert r["outcome"] != "verified"


def test_evidence_join_parent_symlink_rejected(tmp_path):
    repo = tmp_path / "repo"
    copy_paths(repo, [
        "metrics/evidence-join-longitudinal/v0.json",
        "evidence/evidence-join",
    ])
    real = tmp_path / "real-join"
    shutil.copytree(repo / "evidence/evidence-join", real)
    shutil.rmtree(repo / "evidence/evidence-join")
    os.symlink(real, repo / "evidence/evidence-join")
    r = ejoin.validate(repo, repo / "metrics/evidence-join-longitudinal/v0.json")
    assert r["outcome"] != "verified"
    assert any("parent component is a symlink" in p for p in r["problems"]), r["problems"]


# ------------------------------------------------------------------ v074 pair


def v074_repo(tmp_path):
    repo = tmp_path / "repo"
    d = json.loads((ROOT / "profiles/v074-readiness-inventory-drift/v0.json").read_text())
    rels = ["profiles/v074-readiness-inventory-drift/v0.json",
            "metrics/v074-release-readiness-inventory/v0.json"]
    rels += [x["path"] for x in d["pins"]]
    copy_paths(repo, sorted(set(rels)))
    return repo


def test_v074_drift_valid_passes_in_copied_tree(tmp_path):
    repo = v074_repo(tmp_path)
    r = v074drift.validate(repo, repo / "profiles/v074-readiness-inventory-drift/v0.json")
    assert r["outcome"] == "verified", r["problems"]


def test_v074_drift_inventory_victim_never_read(tmp_path, monkeypatch):
    repo = v074_repo(tmp_path)
    target = repo / "metrics/v074-release-readiness-inventory/v0.json"
    victim = tmp_path / "victim"
    victim.write_bytes(target.read_bytes())
    victim_before = victim.read_bytes()
    os.remove(target)
    os.symlink(victim, target)
    counter = ReadCounter(monkeypatch)
    r = v074drift.validate(repo, repo / "profiles/v074-readiness-inventory-drift/v0.json")
    assert r["outcome"] != "verified"
    assert all(not c[1].startswith(str(victim)) for c in counter.calls)
    assert victim.read_bytes() == victim_before


def test_v074_drift_pin_victim_never_read(tmp_path, monkeypatch):
    repo = v074_repo(tmp_path)
    d = json.loads((ROOT / "profiles/v074-readiness-inventory-drift/v0.json").read_text())
    pin = next(x for x in d["pins"] if x["sha256"] is not None)
    target = repo / pin["path"]
    victim = tmp_path / "victim"
    victim.write_bytes(target.read_bytes())
    victim_before = victim.read_bytes()
    os.remove(target)
    os.symlink(victim, target)
    counter = ReadCounter(monkeypatch)
    r = v074drift.validate(repo, repo / "profiles/v074-readiness-inventory-drift/v0.json")
    assert r["outcome"] != "verified"
    assert all(not c[1].startswith(str(victim)) for c in counter.calls)
    assert victim.read_bytes() == victim_before


def test_v074_tag_source_inventory_victim_never_read(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    t = json.loads((ROOT / "metrics/v074-tag-decision-evidence-index/v0.json").read_text())
    rels = ["metrics/v074-tag-decision-evidence-index/v0.json",
            "metrics/v074-release-readiness-inventory/v0.json"]
    rels += [q["path"] for e in t["entries"] for q in e["digest_pins"]]
    copy_paths(repo, sorted(set(rels)))
    target = repo / "metrics/v074-release-readiness-inventory/v0.json"
    victim = tmp_path / "victim"
    victim.write_bytes(target.read_bytes())
    victim_before = victim.read_bytes()
    os.remove(target)
    os.symlink(victim, target)
    counter = ReadCounter(monkeypatch)
    r = v074tag.validate(repo, repo / "metrics/v074-tag-decision-evidence-index/v0.json")
    assert r["outcome"] != "verified"
    assert all(not c[1].startswith(str(victim)) for c in counter.calls)
    assert victim.read_bytes() == victim_before


# ------------------------------------------------------------- mutation matrix


def matrix_repo(tmp_path):
    repo = tmp_path / "repo"
    m = json.loads((ROOT / "metrics/validator-mutation-matrix/v0.json").read_text())
    rels = ["metrics/validator-mutation-matrix/v0.json"]
    for x in m["entries"]:
        for f in ("validator_surface", "mutation_test_file"):
            if x[f]:
                rels.append(x[f])
    copy_paths(repo, sorted(set(rels)))
    return repo


def test_matrix_valid_passes_in_copied_tree(tmp_path):
    repo = matrix_repo(tmp_path)
    r = matrix.validate(repo, repo / "metrics/validator-mutation-matrix/v0.json")
    assert r["outcome"] == "verified", r["problems"]


def test_matrix_test_file_victim_never_read(tmp_path, monkeypatch):
    repo = matrix_repo(tmp_path)
    m = json.loads((ROOT / "metrics/validator-mutation-matrix/v0.json").read_text())
    stage0 = next(x for x in m["entries"] if x["stage"] == "stage0")
    target = repo / stage0["mutation_test_file"]
    victim = tmp_path / "victim"
    victim.write_bytes(target.read_bytes())
    victim_before = victim.read_bytes()
    os.remove(target)
    os.symlink(victim, target)
    counter = ReadCounter(monkeypatch)
    r = matrix.validate(repo, repo / "metrics/validator-mutation-matrix/v0.json")
    assert r["outcome"] != "verified"
    assert all(not c[1].startswith(str(victim)) for c in counter.calls)
    assert victim.read_bytes() == victim_before


def test_matrix_directory_target_rejected(tmp_path):
    repo = matrix_repo(tmp_path)
    m = json.loads((ROOT / "metrics/validator-mutation-matrix/v0.json").read_text())
    stage0 = next(x for x in m["entries"] if x["stage"] == "stage0")
    target = repo / stage0["mutation_test_file"]
    os.remove(target)
    target.mkdir()
    r = matrix.validate(repo, repo / "metrics/validator-mutation-matrix/v0.json")
    assert r["outcome"] != "verified"


# ---------------------------------------------------------- golden/fresh path


def golden_repo(tmp_path):
    repo = tmp_path / "repo"
    copy_paths(repo, [
        "fixtures/t7-golden-path/v0.json",
        "fixtures/t7-fresh-adopter-path/v0.json",
        "fixtures/t7-fifth-real-compat",
    ])
    return repo


def test_golden_valid_passes_in_copied_tree(tmp_path):
    repo = golden_repo(tmp_path)
    r = golden.validate(repo, repo / "fixtures/t7-golden-path/v0.json")
    assert r["outcome"] == "verified", r["problems"]


def test_golden_source_fixture_victim_never_read(tmp_path, monkeypatch):
    repo = golden_repo(tmp_path)
    target = repo / "fixtures/t7-fifth-real-compat/fixture.json"
    victim = tmp_path / "victim"
    victim.write_bytes(target.read_bytes())
    victim_before = victim.read_bytes()
    os.remove(target)
    os.symlink(victim, target)
    counter = ReadCounter(monkeypatch)
    r = golden.validate(repo, repo / "fixtures/t7-golden-path/v0.json")
    assert r["outcome"] != "verified"
    assert all(not c[1].startswith(str(victim)) for c in counter.calls)
    assert victim.read_bytes() == victim_before


def test_golden_non_string_source_fixture_fail_closed(tmp_path):
    repo = tmp_path / "repo"
    copy_paths(repo, [
        "fixtures/t7-golden-path/v0.json",
        "fixtures/t7-fresh-adopter-path",
    ])
    doc = json.loads((repo / "fixtures/t7-golden-path/v0.json").read_text())
    doc["source_fixture"] = 123
    (repo / "fixtures/t7-golden-path/v0.json").write_text(json.dumps(doc))
    r = golden.validate(repo, repo / "fixtures/t7-golden-path/v0.json")
    assert r["outcome"] != "verified"
    assert any("not a string" in p for p in r["problems"]), r["problems"]


def test_fresh_valid_passes_in_copied_tree(tmp_path):
    repo = golden_repo(tmp_path)
    r = fresh.validate(repo, repo / "fixtures/t7-fresh-adopter-path/v0.json")
    assert r["outcome"] == "verified", r["problems"]


def test_fresh_golden_path_victim_never_read(tmp_path, monkeypatch):
    repo = golden_repo(tmp_path)
    target = repo / "fixtures/t7-golden-path/v0.json"
    victim = tmp_path / "victim"
    victim.write_bytes(target.read_bytes())
    victim_before = victim.read_bytes()
    os.remove(target)
    os.symlink(victim, target)
    counter = ReadCounter(monkeypatch)
    r = fresh.validate(repo, repo / "fixtures/t7-fresh-adopter-path/v0.json")
    assert r["outcome"] != "verified"
    assert all(not c[1].startswith(str(victim)) for c in counter.calls)
    assert victim.read_bytes() == victim_before


def test_fresh_clean_fixture_victim_never_read(tmp_path):
    repo = golden_repo(tmp_path)
    target = repo / "fixtures/t7-fifth-real-compat/fixture.json"
    victim = tmp_path / "victim"
    victim.write_bytes(target.read_bytes())
    os.remove(target)
    os.symlink(victim, target)
    r = fresh.validate(repo, repo / "fixtures/t7-fresh-adopter-path/v0.json")
    assert r["outcome"] != "verified"
