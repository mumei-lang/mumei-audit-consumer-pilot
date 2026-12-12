"""R3b-journey closure tests: clean-journey fixture, golden-path crosscheck,
and clean-journey longitudinal matrix — gate-first trees, per-row isolation,
per-read closure, lexical bindings, v074 re-pin regressions.
"""

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

from scripts.validate_clean_journey_fixture import validate as vfix
from scripts.validate_clean_journey_longitudinal_matrix import validate as vmat
from scripts.validate_golden_path_crosscheck import validate as vxcheck

FIXTURE = "fixtures/t7-fifth-real-compat/fixture.json"
XCHECK = "fixtures/t7-golden-path-crosscheck/v0.json"
MATRIX = "fixtures/t7-clean-journey-longitudinal/v0.json"
EVIDENCE = "evidence/t7-fifth-execution"


def copy_paths(repo, rels):
    for rel in rels:
        src = ROOT / rel
        dst = repo / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(src, dst)


def _resolved(path):
    try:
        return str(Path(path).resolve())
    except OSError:
        return str(path)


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


# ------------------------------------------------------- valid / byte-exact


def test_valid_all_verified():
    assert vfix(ROOT, ROOT / FIXTURE)["outcome"] == "verified"
    assert vxcheck(ROOT, ROOT / XCHECK)["outcome"] == "verified"
    assert vmat(ROOT, ROOT / MATRIX)["outcome"] == "verified"


def test_valid_output_byte_exact_regression():
    out = {
        "fixture": vfix(ROOT, ROOT / FIXTURE),
        "crosscheck": vxcheck(ROOT, ROOT / XCHECK),
        "matrix": vmat(ROOT, ROOT / MATRIX),
    }
    data = json.dumps(out, sort_keys=True, default=str).encode()
    assert hashlib.sha256(data).hexdigest() == "13f9b8c25c4d7facae7c9d0929511c325bdc0694cc844de9e48ba1070f0d3b89"
    assert len(data) == 1157


# ------------------------------------------------------- fixture closure


def fixture_repo(tmp_path):
    repo = tmp_path / "repo"
    copy_paths(repo, [FIXTURE, EVIDENCE])
    return repo


def test_fixture_evidence_root_symlink_hard_stop(tmp_path, monkeypatch):
    repo = fixture_repo(tmp_path)
    victim = tmp_path / "victim-noise"
    victim.write_bytes(b" victim bytes unique ")
    target = repo / EVIDENCE / "raw/noise-gate-results.json"
    os.remove(target)
    os.symlink(victim, target)
    counter = ReadCounter(monkeypatch)
    r = vfix(repo, repo / FIXTURE)
    assert r["outcome"] != "verified"
    assert counter.under(repo / EVIDENCE) == []
    assert victim.read_bytes() == b" victim bytes unique "


def test_fixture_fifo_no_hang_zero_reads(tmp_path, monkeypatch):
    repo = fixture_repo(tmp_path)
    os.mkfifo(repo / EVIDENCE / "raw/pipe")
    counter = ReadCounter(monkeypatch)
    r = vfix(repo, repo / FIXTURE)
    assert r["outcome"] != "verified"
    assert counter.under(repo / EVIDENCE) == []


def test_fixture_index_entry_traversal_never_read(tmp_path, monkeypatch):
    repo = fixture_repo(tmp_path)
    victim = tmp_path / "victim-rec"
    victim.write_bytes(b"traversal victim unique")
    idx_path = repo / EVIDENCE / "raw/artifact-digest-index.json"
    if not idx_path.is_file():
        # locate actual index path from fixture
        fx = json.loads((repo / FIXTURE).read_text())
        idx_path = repo / EVIDENCE / fx["artifact_index_path"]
    idx = json.loads(idx_path.read_text())
    idx["files"][0]["path"] = os.path.relpath(victim, repo / EVIDENCE)
    idx_path.write_text(json.dumps(idx))
    counter = ReadCounter(monkeypatch)
    r = vfix(repo, repo / FIXTURE)
    assert r["outcome"] != "verified"
    assert counter.reads_of(victim) == []
    assert victim.read_bytes() == b"traversal victim unique"


def test_fixture_evidence_root_non_string_fail_closed(tmp_path):
    repo = fixture_repo(tmp_path)
    fx = json.loads((repo / FIXTURE).read_text())
    fx["evidence_root"] = 123
    (repo / FIXTURE).write_text(json.dumps(fx))
    r = vfix(repo, repo / FIXTURE)
    assert r["outcome"] != "verified"


def test_fixture_clean_tree_nonvacuous(tmp_path, monkeypatch):
    repo = fixture_repo(tmp_path)
    counter = ReadCounter(monkeypatch)
    r = vfix(repo, repo / FIXTURE)
    assert r["outcome"] == "verified"
    assert len(counter.under(repo / EVIDENCE)) > 5


# ------------------------------------------------------- crosscheck closure


def xcheck_repo(tmp_path):
    repo = tmp_path / "repo"
    copy_paths(repo, [
        XCHECK, "fixtures/t7-golden-path/v0.json", "fixtures/t7-fresh-adopter-path/v0.json",
        FIXTURE, EVIDENCE,
    ])
    return repo


def test_xcheck_evidence_tree_symlink_hard_stop(tmp_path, monkeypatch):
    repo = xcheck_repo(tmp_path)
    victim = tmp_path / "victim-x"
    victim.write_bytes(b"x victim unique")
    target = repo / EVIDENCE / "raw/noise-gate-results.json"
    os.remove(target)
    os.symlink(victim, target)
    counter = ReadCounter(monkeypatch)
    r = vxcheck(repo, repo / XCHECK)
    assert r["outcome"] != "verified"
    assert counter.under(repo / EVIDENCE) == []
    assert victim.read_bytes() == b"x victim unique"


def test_xcheck_golden_path_symlink_ref_never_read(tmp_path, monkeypatch):
    repo = xcheck_repo(tmp_path)
    victim = tmp_path / "victim-gp"
    original = (repo / "fixtures/t7-golden-path/v0.json").read_bytes()
    victim.write_bytes(original)
    os.remove(repo / "fixtures/t7-golden-path/v0.json")
    os.symlink(victim, repo / "fixtures/t7-golden-path/v0.json")
    counter = ReadCounter(monkeypatch)
    r = vxcheck(repo, repo / XCHECK)
    assert r["outcome"] != "verified"
    assert counter.reads_of(victim) == []
    assert victim.read_bytes() == original


def test_xcheck_record_traversal_never_read(tmp_path, monkeypatch):
    repo = xcheck_repo(tmp_path)
    victim = tmp_path / "victim-rec-x"
    victim.write_bytes(b"x traversal victim")
    # poison a required record entry via the fixture chain: mutate the
    # crosscheck artifact's evidence files indirectly is complex; instead
    # verify per-record closure via a symlinked record inside the tree
    target = repo / EVIDENCE / "raw/gate-reading-record.json"
    if target.is_file():
        os.remove(target)
        os.symlink(victim, target)
    counter = ReadCounter(monkeypatch)
    r = vxcheck(repo, repo / XCHECK)
    assert r["outcome"] != "verified"
    assert counter.reads_of(victim) == []


# ------------------------------------------------------- matrix isolation


def matrix_repo(tmp_path):
    repo = tmp_path / "repo"
    copy_paths(repo, [MATRIX, FIXTURE, EVIDENCE, "evidence/t7-first-execution", "evidence/t7-second-execution",
                      "evidence/t7-third-execution", "evidence/t7-fourth-execution"])
    return repo


def matrix_rows():
    return json.loads((ROOT / MATRIX).read_text())["entries"]


def test_matrix_one_row_contamination_isolated(tmp_path, monkeypatch):
    repo = matrix_repo(tmp_path)
    rows = matrix_rows()
    contaminated = rows[0]["evidence_root"]
    other = rows[1]["evidence_root"]
    target = repo / contaminated / "raw/gate-reading-record.json"
    if not target.is_file():
        target = repo / contaminated / "raw"
        target.mkdir(parents=True, exist_ok=True)
        target = target / "gate-reading-record.json"
        target.write_text("{}")
    victim = tmp_path / "victim-row"
    victim.write_bytes(b"row victim unique")
    os.remove(target) if target.exists() or target.is_symlink() else None
    os.symlink(victim, target)
    counter = ReadCounter(monkeypatch)
    r = vmat(repo, repo / MATRIX)
    assert r["outcome"] != "verified"
    # contaminated row hard-stopped: zero reads inside it
    assert counter.under(repo / contaminated) == []
    # unrelated row not over-gated: no contamination problems reference it
    assert not any(other in p and ("symlink" in p or "non-regular" in p) for p in r["problems"])


def test_matrix_record_absolute_victim_never_read(tmp_path, monkeypatch):
    repo = matrix_repo(tmp_path)
    victim = tmp_path / "victim-abs"
    victim.write_bytes(b"matrix abs victim")
    mat = json.loads((repo / MATRIX).read_text())
    mat["entries"][0]["key_records"][0]["path"] = str(victim)
    (repo / MATRIX).write_text(json.dumps(mat))
    counter = ReadCounter(monkeypatch)
    r = vmat(repo, repo / MATRIX)
    assert r["outcome"] != "verified"
    assert counter.reads_of(victim) == []
    assert victim.read_bytes() == b"matrix abs victim"


def test_matrix_root_parent_symlink_rejected(tmp_path):
    repo = tmp_path / "repo"
    copy_paths(repo, [MATRIX, FIXTURE, EVIDENCE])
    rows = matrix_rows()
    first = rows[0]["evidence_root"]
    real = tmp_path / "real-row"
    src = ROOT / first
    if src.is_dir():
        shutil.copytree(src, real)
    else:
        real.mkdir()
    (repo / Path(first).parent).mkdir(parents=True, exist_ok=True)
    os.symlink(real, repo / first)
    r = vmat(repo, repo / MATRIX)
    assert r["outcome"] != "verified"


def test_matrix_artifact_index_non_string_fail_closed(tmp_path):
    repo = matrix_repo(tmp_path)
    mat = json.loads((repo / MATRIX).read_text())
    for entry in mat["entries"]:
        if entry.get("artifact_index_path") is not None:
            entry["artifact_index_path"] = 123
            break
    (repo / MATRIX).write_text(json.dumps(mat))
    r = vmat(repo, repo / MATRIX)
    assert r["outcome"] != "verified"
    assert any("not a string" in p for p in r["problems"])


def test_dangling_symlink_in_fixture_tree_fails(tmp_path):
    repo = fixture_repo(tmp_path)
    os.symlink(tmp_path / "does-not-exist", repo / EVIDENCE / "raw/dangling.json")
    r = vfix(repo, repo / FIXTURE)
    assert r["outcome"] != "verified"


# ------------------------------------------------------- v074 re-pin


def test_v074_repins_regressions():
    import scripts.validate_v074_release_readiness_inventory_drift as v074d
    import scripts.validate_v074_tag_decision_evidence_index as v074t
    r1 = v074d.validate(ROOT, ROOT / "profiles/v074-readiness-inventory-drift/v0.json")
    r2 = v074t.validate(ROOT, ROOT / "metrics/v074-tag-decision-evidence-index/v0.json")
    assert r1["outcome"] == "verified", r1["problems"][:2]
    assert r2["outcome"] == "verified", r2["problems"][:2]
    # new pin values match current script bytes
    inv = json.loads((ROOT / "profiles/v074-readiness-inventory-drift/v0.json").read_text())
    flat = json.dumps(inv)
    for f in ("scripts/validate_clean_journey_fixture.py", "scripts/validate_clean_journey_longitudinal_matrix.py"):
        data = (ROOT / f).read_bytes()
        assert hashlib.sha256(data).hexdigest() in flat
    # pre-migration digests must no longer be pinned
    assert "e36e99fb72f0479fb0ceb9d3350310ac31f530b790286107a6dc4e9ffb699b34" not in flat
    assert "2ea79798db52767c427cf410e492d611455cb2d3f4af74972be67c76fd396083" not in flat
    # unrelated pins intact
    assert "8957b8a5752adee681b9e8811ec2a3924cdebaba158a7b3d58ac5dec0063be77" in flat
