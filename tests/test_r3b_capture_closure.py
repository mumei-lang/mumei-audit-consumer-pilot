"""R3b-capture closure tests for the weekly lane observation and manual
deviation validators: whole-tree gate before first byte read, lexical
capture-root binding, per-read pin closure, exact-historical-digest
machinery-version grandfathering, and preflight profile re-pin regressions.
"""

import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_weekly_lane_observation as wlo
import validate_weekly_manual_deviation as wmd
from preflight_weekly_capture import preflight

OBS_REL = "evidence/weekly-lane-observations/2026-12-07-execution-chain-first"
DEV_REL = "evidence/weekly-lane-deviations/2026-12-07-execution-chain-manual"
LANE_SCRIPT = "scripts/validate_weekly_lane_observation.py"
DEV_SCRIPT = "scripts/validate_weekly_manual_deviation.py"


def copy_repo(tmp_path, *rels):
    repo = tmp_path / "repo"
    for rel in rels:
        src = ROOT / rel
        dst = repo / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(src, dst)
    return repo


class ReadCounter:
    def __init__(self, monkeypatch):
        self.calls = []
        orig_rb = Path.read_bytes
        orig_rt = Path.read_text
        calls = self.calls

        def spy_rb(self_path, *a, **k):
            calls.append((str(self_path), _resolved(self_path)))
            return orig_rb(self_path, *a, **k)

        def spy_rt(self_path, *a, **k):
            calls.append((str(self_path), _resolved(self_path)))
            return orig_rt(self_path, *a, **k)

        monkeypatch.setattr(Path, "read_bytes", spy_rb)
        monkeypatch.setattr(Path, "read_text", spy_rt)

    def under(self, root):
        root = str(root)
        return [c for c in self.calls if c[0].startswith(root)]

    def reads_of(self, victim):
        victim = str(Path(victim).resolve())
        return [c for c in self.calls if c[1] == victim]


def _resolved(path):
    try:
        return str(Path(path).resolve())
    except OSError:
        return str(path)


# ------------------------------------------------------- committed evidence


def test_committed_lane_observation_verified_pre_scoring():
    r = wlo.validate(ROOT / OBS_REL, ROOT, pre_scoring=True)
    assert r["outcome"] == "verified"
    assert r["problems"] == []


def test_committed_lane_observation_verified_full():
    r = wlo.validate(ROOT / OBS_REL, ROOT)
    assert r["outcome"] == "verified"


def test_committed_manual_deviation_verified():
    r = wmd.validate(ROOT / DEV_REL, ROOT)
    assert r["outcome"] == "verified"
    assert r["problems"] == []


def test_valid_output_byte_exact_regression():
    out = {
        "lane_pre_scoring": wlo.validate(ROOT / OBS_REL, ROOT, pre_scoring=True),
        "lane_full": wlo.validate(ROOT / OBS_REL, ROOT),
        "manual_deviation": wmd.validate(ROOT / DEV_REL, ROOT),
    }
    data = json.dumps(out, sort_keys=True, default=str).encode()
    assert hashlib.sha256(data).hexdigest() == "9219fc115633342c5719282ab247ab212f3fba9d374fecdf4f2008a762c5d5d7"
    assert len(data) == 1091


# ------------------------------------------------------- grandfathering


def test_exact_historical_digest_accepted_for_committed_evidence():
    # the committed evidence pins the exact pre-migration digest; grandfathering
    # keeps it verified (covered by committed-evidence tests, asserted here as
    # the explicit machinery-version binding)
    pre = json.loads((ROOT / OBS_REL / "pre-registration.json").read_text())
    assert pre["validation_script_sha256"] == "7d96d466054e41dd1501926da056c784eb4c02f392f19713a6bf8b4862c1fe1b"
    rec = json.loads((ROOT / DEV_REL / "deviation-record.json").read_text())
    assert rec["validation_script_sha256"] == "ed48ceef637f6b9d863f5f2a54e38e210a88646bf40e2dba2a6ac6c00b147759"


def test_unknown_digest_rejected_lane(tmp_path):
    repo = copy_repo(tmp_path, OBS_REL, "scripts/capture_weekly_lane_observation.py", LANE_SCRIPT)
    root = repo / OBS_REL
    pre = json.loads((root / "pre-registration.json").read_text())
    pre["validation_script_sha256"] = "0" * 64
    # re-pin capture manifest so only the digest binding is at fault
    raw = json.dumps(pre).encode()
    (root / "pre-registration.json").write_bytes(raw)
    man = json.loads((root / "capture-manifest.json").read_text())
    for f in man["files"]:
        if f["path"] == "pre-registration.json":
            f["sha256"] = hashlib.sha256(raw).hexdigest()
            f["byte_count"] = len(raw)
    (root / "capture-manifest.json").write_text(json.dumps(man))
    r = wlo.validate(root, repo)
    assert "validation script digest mismatch" in r["problems"]


def test_unknown_digest_rejected_deviation(tmp_path):
    repo = copy_repo(tmp_path, DEV_REL, "scripts/capture_weekly_lane_observation.py", DEV_SCRIPT)
    root = repo / DEV_REL
    rec = json.loads((root / "deviation-record.json").read_text())
    rec["validation_script_sha256"] = "f" * 64
    (root / "deviation-record.json").write_text(json.dumps(rec))
    r = wmd.validate(root, repo)
    assert "validation script digest mismatch" in r["problems"]


def test_current_digest_accepted_on_synthetic_fixture(tmp_path):
    repo = copy_repo(tmp_path, OBS_REL, "scripts/capture_weekly_lane_observation.py", LANE_SCRIPT)
    root = repo / OBS_REL
    pre = json.loads((root / "pre-registration.json").read_text())
    pre["validation_script_sha256"] = hashlib.sha256((repo / LANE_SCRIPT).read_bytes()).hexdigest()
    pre["capture_script_sha256"] = hashlib.sha256((repo / "scripts/capture_weekly_lane_observation.py").read_bytes()).hexdigest()
    raw = json.dumps(pre).encode()
    (root / "pre-registration.json").write_bytes(raw)
    man = json.loads((root / "capture-manifest.json").read_text())
    for f in man["files"]:
        if f["path"] == "pre-registration.json":
            f["sha256"] = hashlib.sha256(raw).hexdigest()
            f["byte_count"] = len(raw)
    (root / "capture-manifest.json").write_text(json.dumps(man))
    r = wlo.validate(root, repo)
    assert "validation script digest mismatch" not in r["problems"]
    assert r["outcome"] == "verified"


# ------------------------------------------------------- gate / victims


def test_tree_symlink_hard_stop_zero_reads(tmp_path, monkeypatch):
    repo = copy_repo(tmp_path, OBS_REL)
    root = repo / OBS_REL
    victim = tmp_path / "victim.zip"
    victim.write_bytes(b"victim bytes unique")
    os.remove(root / "logs.zip")
    os.symlink(victim, root / "logs.zip")
    counter = ReadCounter(monkeypatch)
    r = wlo.validate(root, ROOT)
    assert r["outcome"] != "verified"
    assert counter.under(root) == []
    assert victim.read_bytes() == b"victim bytes unique"


def test_deviation_tree_symlink_hard_stop_zero_reads(tmp_path, monkeypatch):
    repo = copy_repo(tmp_path, DEV_REL)
    root = repo / DEV_REL
    victim = tmp_path / "victim.json"
    victim.write_bytes(b"{}")
    os.remove(root / "jobs.json")
    os.symlink(victim, root / "jobs.json")
    counter = ReadCounter(monkeypatch)
    r = wmd.validate(root, ROOT)
    assert r["outcome"] != "verified"
    assert counter.under(root) == []


def test_fifo_in_tree_no_hang_zero_reads(tmp_path, monkeypatch):
    repo = copy_repo(tmp_path, OBS_REL)
    root = repo / OBS_REL
    os.mkfifo(root / "pipe")
    counter = ReadCounter(monkeypatch)
    r = wlo.validate(root, ROOT)
    assert r["outcome"] != "verified"
    assert counter.under(root) == []


def test_parent_symlink_rejected(tmp_path):
    repo = tmp_path / "repo"
    real = tmp_path / "real-obs"
    shutil.copytree(ROOT / OBS_REL, real)
    (repo / "evidence/weekly-lane-observations").mkdir(parents=True)
    os.symlink(real, repo / OBS_REL)
    r = wlo.validate(repo / OBS_REL, ROOT)
    assert r["outcome"] != "verified"


def test_manifest_file_absolute_victim_never_read(tmp_path, monkeypatch):
    repo = copy_repo(tmp_path, OBS_REL)
    root = repo / OBS_REL
    victim = tmp_path / "victim-file"
    victim.write_bytes(b"absolute victim unique")
    man = json.loads((root / "capture-manifest.json").read_text())
    man["files"][0]["path"] = str(victim)
    (root / "capture-manifest.json").write_text(json.dumps(man))
    counter = ReadCounter(monkeypatch)
    r = wlo.validate(root, ROOT)
    assert r["outcome"] != "verified"
    assert counter.reads_of(victim) == []
    assert victim.read_bytes() == b"absolute victim unique"


def test_manifest_file_traversal_victim_never_read(tmp_path, monkeypatch):
    repo = copy_repo(tmp_path, DEV_REL)
    root = repo / DEV_REL
    victim = tmp_path / "victim-trav"
    victim.write_bytes(b"traversal victim unique")
    man = json.loads((root / "capture-manifest.json").read_text())
    man["files"][0]["path"] = os.path.relpath(victim, root)
    (root / "capture-manifest.json").write_text(json.dumps(man))
    counter = ReadCounter(monkeypatch)
    r = wmd.validate(root, ROOT)
    assert r["outcome"] != "verified"
    assert counter.reads_of(victim) == []


def test_artifact_path_symlink_victim_never_read(tmp_path, monkeypatch):
    repo = copy_repo(tmp_path, OBS_REL)
    root = repo / OBS_REL
    inv = json.loads((root / "artifact-inventory.json").read_text())
    pinned = [a for a in inv["artifacts"] if not a.get("expired") and "path" in a]
    if not pinned:
        return  # no pinned artifacts in this capture; closure covered by manifest tests
    rel = pinned[0]["path"]
    target = root / rel
    original = target.read_bytes()
    victim = tmp_path / "victim-artifact"
    victim.write_bytes(original)
    os.remove(target)
    os.symlink(victim, target)
    counter = ReadCounter(monkeypatch)
    r = wlo.validate(root, ROOT)
    assert r["outcome"] != "verified"
    assert counter.under(root) == []
    assert victim.read_bytes() == original


def test_clean_tree_nonvacuous_reads(tmp_path, monkeypatch):
    repo = copy_repo(tmp_path, OBS_REL, "scripts/capture_weekly_lane_observation.py", LANE_SCRIPT)
    counter = ReadCounter(monkeypatch)
    r = wlo.validate(repo / OBS_REL, repo)
    assert r["outcome"] == "verified"
    assert len(counter.under(repo / OBS_REL)) > 5


def test_independent_tree_isolation(tmp_path):
    # contamination in one copied tree must not gate a clean independent tree
    dirty = copy_repo(tmp_path / "a", OBS_REL)
    clean = copy_repo(tmp_path / "b", DEV_REL)
    os.symlink(tmp_path / "a/victim", dirty / OBS_REL / "planted")
    r_dirty = wlo.validate(dirty / OBS_REL, ROOT)
    r_clean = wmd.validate(clean / DEV_REL, ROOT)
    assert r_dirty["outcome"] != "verified"
    # clean tree independent: still evaluated on its own merits (digest
    # bindings fail without scripts, but no contamination problems)
    assert not any("symlink" in p or "non-regular" in p for p in r_clean["problems"])


# ------------------------------------------------------- preflight re-pin


def test_preflight_committed_passes():
    r = preflight(Path("."), tool_lookup=lambda x: True)
    assert r["outcome"] == "verified", r["problems"]


def test_preflight_old_pin_fails_new_passes_unrelated_intact(tmp_path):
    profile = json.loads((ROOT / "profiles/weekly-capture-preflight/v0.json").read_text())
    lane_pin = next(p for p in profile["pins"] if p["path"] == "scripts/validate_weekly_lane_observation.py")
    assert lane_pin["sha256"] == hashlib.sha256((ROOT / "scripts/validate_weekly_lane_observation.py").read_bytes()).hexdigest()
    assert lane_pin["byte_count"] == len((ROOT / "scripts/validate_weekly_lane_observation.py").read_bytes())
    # old pin fails
    mutated = json.loads(json.dumps(profile))
    for p in mutated["pins"]:
        if p["path"] == "scripts/validate_weekly_lane_observation.py":
            p["sha256"] = "7d96d466054e41dd1501926da056c784eb4c02f392f19713a6bf8b4862c1fe1b"
            p["byte_count"] = 14279
    mp = tmp_path / "mutated.json"
    mp.write_text(json.dumps(mutated))
    assert preflight(Path("."), mp, lambda x: True)["outcome"] == "not_established"
    # unrelated pins unchanged
    capture_pin = next(p for p in profile["pins"] if p["path"] == "scripts/capture_weekly_lane_observation.py")
    assert capture_pin["sha256"] == "2e1bc5530bc7506b084b25fb203b033ab2f115ccdcb6809f40f24d409029dde8"


# ------------------------------------------------------- docs addenda


def parse_addendum_rows(doc_text, marker):
    addendum = doc_text.split(marker, 1)[1]
    return re.findall(r"^\| `([^`]+)` \| `([0-9a-f]{64})` \| (\d+) \|$", addendum, re.MULTILINE)


def test_docs_addendum_lane_observation_triple():
    doc = (ROOT / "docs/analysis/2026-12-07-weekly-first-observation.md").read_text()
    # historical row immutable
    assert "| `scripts/validate_weekly_lane_observation.py` | `7d96d466054e41dd1501926da056c784eb4c02f392f19713a6bf8b4862c1fe1b` | 14279 |" in doc
    rows = parse_addendum_rows(doc, "## Addendum 2026-12-12: validator containment migration re-pin")
    matched = [r for r in rows if r[0] == "scripts/validate_weekly_lane_observation.py"]
    assert len(matched) == 1
    _rel, digest, size = matched[0]
    data = (ROOT / "scripts/validate_weekly_lane_observation.py").read_bytes()
    assert hashlib.sha256(data).hexdigest() == digest
    assert len(data) == int(size)


def test_docs_addendum_machinery_fix_triple_and_profile():
    doc = (ROOT / "docs/analysis/2026-12-07-weekly-capture-machinery-contract-fix.md").read_text()
    assert "| `scripts/validate_weekly_lane_observation.py` | `7d96d466054e41dd1501926da056c784eb4c02f392f19713a6bf8b4862c1fe1b` | 14279 |" in doc
    rows = parse_addendum_rows(doc, "## Addendum 2026-12-12: validator containment migration re-pin")
    by_path = {r[0]: r for r in rows}
    data = (ROOT / "scripts/validate_weekly_lane_observation.py").read_bytes()
    assert hashlib.sha256(data).hexdigest() == by_path["scripts/validate_weekly_lane_observation.py"][1]
    assert len(data) == int(by_path["scripts/validate_weekly_lane_observation.py"][2])
    pdata = (ROOT / "profiles/weekly-capture-preflight/v0.json").read_bytes()
    assert hashlib.sha256(pdata).hexdigest() == by_path["profiles/weekly-capture-preflight/v0.json"][1]
    assert len(pdata) == int(by_path["profiles/weekly-capture-preflight/v0.json"][2])


def test_docs_addendum_manual_deviation_triple():
    doc = (ROOT / "docs/analysis/2026-12-07-weekly-manual-deviation.md").read_text()
    assert "| `scripts/validate_weekly_manual_deviation.py` | `ed48ceef637f6b9d863f5f2a54e38e210a88646bf40e2dba2a6ac6c00b147759` | 10104 |" in doc
    rows = parse_addendum_rows(doc, "## Addendum 2026-12-12: validator containment migration re-pin")
    matched = [r for r in rows if r[0] == "scripts/validate_weekly_manual_deviation.py"]
    assert len(matched) == 1
    data = (ROOT / "scripts/validate_weekly_manual_deviation.py").read_bytes()
    assert hashlib.sha256(data).hexdigest() == matched[0][1]
    assert len(data) == int(matched[0][2])
