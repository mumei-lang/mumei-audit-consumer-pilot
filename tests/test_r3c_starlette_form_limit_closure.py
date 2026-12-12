"""R3c closure tests for the Starlette positive-control form-limit validator.

The whole-root contamination gate must run before the first byte of the
pinlist or any pinned target is read: symlink/FIFO carriers are detected
without being followed, the exact 21-file evidence contract stays closed,
and valid committed evidence output is byte-exact.
"""

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_starlette_positive_control_form_limit as v

EVIDENCE_REL = "evidence/starlette-positive-control-form-limit"
ARTIFACT_REL = "metrics/starlette-positive-control-form-limit/v0.json"


def make_repo(tmp_path):
    repo = tmp_path / "repo"
    src = ROOT / EVIDENCE_REL
    dst = repo / EVIDENCE_REL
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst)
    return repo


def validate(repo):
    return v.validate(repo, ROOT / ARTIFACT_REL)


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


def test_valid_committed_evidence_verified():
    r = v.validate(ROOT, ROOT / ARTIFACT_REL)
    assert r["outcome"] == "verified"
    assert r["problems"] == []


def test_valid_output_byte_exact_regression():
    out = v.validate(ROOT, ROOT / ARTIFACT_REL)
    data = json.dumps(out, sort_keys=True, default=str).encode()
    assert hashlib.sha256(data).hexdigest() == "85ca582d2991f3b5c25c78d89cfbac1fe92a2eca5319af2e889935159a996230"
    assert len(data) == 1707


def test_pinlist_symlink_zero_reads(tmp_path, monkeypatch):
    repo = make_repo(tmp_path)
    victim = tmp_path / "victim-pinlist"
    victim.write_bytes(b"x" * 100)
    os.remove(repo / EVIDENCE_REL / "CONSUMER_PINLIST.sha256")
    os.symlink(victim, repo / EVIDENCE_REL / "CONSUMER_PINLIST.sha256")
    counter = ReadCounter(monkeypatch)
    r = validate(repo)
    assert r["outcome"] != "verified"
    assert any("symlink" in p for p in r["problems"])
    assert counter.under(repo) == []
    assert victim.read_bytes() == b"x" * 100


def test_pinlist_fifo_no_hang_zero_reads(tmp_path, monkeypatch):
    repo = make_repo(tmp_path)
    os.remove(repo / EVIDENCE_REL / "CONSUMER_PINLIST.sha256")
    os.mkfifo(repo / EVIDENCE_REL / "CONSUMER_PINLIST.sha256")
    counter = ReadCounter(monkeypatch)
    r = validate(repo)
    assert r["outcome"] != "verified"
    assert counter.under(repo) == []


def test_target_victim_symlink_byte_identical_never_verified(tmp_path, monkeypatch):
    repo = make_repo(tmp_path)
    target = repo / EVIDENCE_REL / "raw/target_manifest.json"
    original = target.read_bytes()
    victim = tmp_path / "victim-target"
    victim.write_bytes(original)
    os.remove(target)
    os.symlink(victim, target)
    counter = ReadCounter(monkeypatch)
    r = validate(repo)
    assert r["outcome"] != "verified"
    assert counter.under(repo) == []
    assert victim.read_bytes() == original


def test_target_victim_symlink_byte_differing_never_verified(tmp_path):
    repo = make_repo(tmp_path)
    target = repo / EVIDENCE_REL / "raw/triage_verdicts.json"
    victim = tmp_path / "victim-triage"
    victim.write_bytes(b'{"attacker": true}')
    os.remove(target)
    os.symlink(victim, target)
    r = validate(repo)
    assert r["outcome"] != "verified"
    assert victim.read_bytes() == b'{"attacker": true}'


def test_extra_file_closed_set_fails(tmp_path):
    repo = make_repo(tmp_path)
    (repo / EVIDENCE_REL / "stray.txt").write_text("stray")
    r = validate(repo)
    assert r["outcome"] != "verified"
    assert any("closed file set" in p for p in r["problems"])


def test_missing_file_closed_set_fails(tmp_path):
    repo = make_repo(tmp_path)
    os.remove(repo / EVIDENCE_REL / "raw/starlette-LICENSE.md")
    r = validate(repo)
    assert r["outcome"] != "verified"


def test_dangling_symlink_fails(tmp_path):
    repo = make_repo(tmp_path)
    os.symlink(tmp_path / "does-not-exist", repo / EVIDENCE_REL / "raw/dangling.json")
    r = validate(repo)
    assert r["outcome"] != "verified"


def test_fifo_entry_fails(tmp_path):
    repo = make_repo(tmp_path)
    os.mkfifo(repo / EVIDENCE_REL / "raw/pipe.json")
    r = validate(repo)
    assert r["outcome"] != "verified"


def test_parent_symlink_fails(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    real = tmp_path / "real-evidence"
    shutil.copytree(ROOT / EVIDENCE_REL, real)
    (repo / "evidence").mkdir(parents=True)
    os.symlink(real, repo / "evidence/starlette-positive-control-form-limit")
    counter = ReadCounter(monkeypatch)
    r = validate(repo)
    assert r["outcome"] != "verified"
    assert counter.under(real) == [] or all(
        not c[1].startswith(str(real)) for c in counter.calls
    )


def test_clean_tree_nonvacuous_reads(tmp_path, monkeypatch):
    repo = make_repo(tmp_path)
    counter = ReadCounter(monkeypatch)
    r = validate(repo)
    assert r["outcome"] == "verified"
    assert len(counter.under(repo)) > 20


def test_root_itself_symlink_fails(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    outside = tmp_path / "outside"
    shutil.copytree(ROOT / EVIDENCE_REL, outside)
    (repo / "evidence").mkdir(parents=True)
    os.symlink(outside, repo / "evidence/starlette-positive-control-form-limit")
    counter = ReadCounter(monkeypatch)
    r = validate(repo)
    assert r["outcome"] != "verified"
    reads = [c for c in counter.calls if c[1].startswith(str(outside)) or c[1].startswith(str(repo))]
    assert reads == []


def test_nested_symlinked_directory_fails(tmp_path, monkeypatch):
    repo = make_repo(tmp_path)
    victim_dir = tmp_path / "victim-dir"
    victim_dir.mkdir()
    (victim_dir / "evil.json").write_text("{}")
    os.symlink(victim_dir, repo / EVIDENCE_REL / "raw/nested")
    counter = ReadCounter(monkeypatch)
    r = validate(repo)
    assert r["outcome"] != "verified"
    assert counter.under(victim_dir) == []
