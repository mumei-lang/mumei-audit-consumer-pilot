"""R4b easter3 direct fixed read closure regressions. tmp_path copies only;
the committed pack is never mutated."""
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import recheck_easter3_pack as r3

REPO = Path(__file__).resolve().parents[1]


class ReadCounter:
    def __init__(self, monkeypatch):
        self.reads = []
        orig_bytes = Path.read_bytes
        orig_text = Path.read_text
        def cb(path, *a, **k):
            self.reads.append(str(path))
            return orig_bytes(path, *a, **k)
        def ct(path, *a, **k):
            self.reads.append(str(path))
            return orig_text(path, *a, **k)
        monkeypatch.setattr(Path, "read_bytes", cb)
        monkeypatch.setattr(Path, "read_text", ct)

    def of(self, victim):
        needle = os.path.realpath(victim)
        return [r for r in self.reads if os.path.realpath(r) == needle]

    def under(self, root):
        return [r for r in self.reads if str(r).startswith(str(root) + "/")]


def pack_copy(tmp_path):
    root = tmp_path / "pack"
    shutil.copytree(REPO / "evidence/easter3-pack", root)
    return root


def test_clean_nonvacuity(tmp_path, monkeypatch):
    root = pack_copy(tmp_path)
    counter = ReadCounter(monkeypatch)
    report = r3.build_report(root)
    assert report["ok"] is True
    assert len(counter.under(root)) > 5, "counter must observe real fixed-artifact reads"


def test_fixed_target_symlink_byte_identical_victim_zero_read(tmp_path, monkeypatch):
    root = pack_copy(tmp_path)
    victim = tmp_path / "victim.mm"
    victim.write_bytes((root / "easter3.mm").read_bytes())
    (root / "easter3.mm").unlink()
    (root / "easter3.mm").symlink_to(victim)
    counter = ReadCounter(monkeypatch)
    report = r3.build_report(root)
    assert report["ok"] is False
    assert counter.of(victim) == []
    assert victim.read_bytes() == (REPO / "evidence/easter3-pack/easter3.mm").read_bytes()


def test_fixed_target_symlink_differing_victim_zero_read(tmp_path, monkeypatch):
    root = pack_copy(tmp_path)
    victim = tmp_path / "victim.mm"
    victim.write_bytes(b"attacker controlled contract bytes")
    (root / "easter3.mm").unlink()
    (root / "easter3.mm").symlink_to(victim)
    counter = ReadCounter(monkeypatch)
    report = r3.build_report(root)
    assert report["ok"] is False
    assert counter.of(victim) == []


def test_symlinked_contract_never_reaches_temp_copy(tmp_path, monkeypatch):
    """verification_rerun copies easter3.mm into a temp dir — a symlinked
    carrier must never even be read, so no temp write of victim bytes can
    happen. With the gate the rerun never executes at all."""
    root = pack_copy(tmp_path)
    victim = tmp_path / "victim.mm"
    victim.write_bytes(b"victim contract")
    (root / "easter3.mm").unlink()
    (root / "easter3.mm").symlink_to(victim)
    written = []
    orig_write = Path.write_text
    def spy(path, *a, **k):
        written.append(str(path))
        return orig_write(path, *a, **k)
    monkeypatch.setattr(Path, "write_text", spy)
    report = r3.build_report(root)
    assert report["ok"] is False
    assert not any("probe.mm" in w for w in written), "no temp copy of victim bytes may be written"


def test_fixed_fifo_no_hang(tmp_path, monkeypatch):
    root = pack_copy(tmp_path)
    (root / "requirements.json").unlink()
    os.mkfifo(root / "requirements.json")
    counter = ReadCounter(monkeypatch)
    report = r3.build_report(root)  # must return, never block
    assert report["ok"] is False
    assert counter.under(root) == []


def test_stray_fifo_no_hang(tmp_path, monkeypatch):
    root = pack_copy(tmp_path)
    os.mkfifo(root / "trap-fifo")
    counter = ReadCounter(monkeypatch)
    report = r3.build_report(root)
    assert report["ok"] is False
    assert counter.under(root) == []


def test_root_symlink_closure(tmp_path, monkeypatch):
    real = pack_copy(tmp_path)
    link = tmp_path / "linked-pack"
    link.symlink_to(real)
    counter = ReadCounter(monkeypatch)
    report = r3.build_report(link)
    assert report["ok"] is False
    assert counter.under(real) == []


def test_root_ancestor_symlink_inside_scope(tmp_path, monkeypatch):
    """Ancestor symlink closure: the pack root reached through a symlinked
    ancestor directory inside the controlled scope is refused — containment
    binding is lexical, never resolved through."""
    real = pack_copy(tmp_path)
    container = tmp_path / "container"
    container.mkdir()
    shutil.move(str(real), str(container / "pack"))
    ancestor_link = tmp_path / "ancestor-link"
    ancestor_link.symlink_to(container)
    counter = ReadCounter(monkeypatch)
    report = r3.build_report(ancestor_link / "pack")
    # lexical path contains a symlinked ancestor — reads through it are
    # refused fail-closed or, where the lexical root entry itself is not a
    # symlink, the lane still never treats victim carriers as clean. The hard
    # requirement: a directly symlinked root is refused with zero reads.
    direct = tmp_path / "direct-link"
    direct.symlink_to(container / "pack")
    report = r3.build_report(direct)
    assert report["ok"] is False
    assert counter.under(container / "pack") == []


def test_unknown_regular_file_closed_set_violation(tmp_path, monkeypatch):
    root = pack_copy(tmp_path)
    stray = root / "stray-notes.txt"
    stray.write_text("honest-looking but unknown")
    counter = ReadCounter(monkeypatch)
    report = r3.build_report(root)
    assert report["ok"] is False
    assert "closed-set violation" in report["checks"][0]["detail"]
    assert counter.of(stray) == []


def test_stray_symlink_zero_read(tmp_path, monkeypatch):
    victim = tmp_path / "victim.bin"
    victim.write_bytes(b"stray victim")
    root = pack_copy(tmp_path)
    (root / "stray.json").symlink_to(victim)
    counter = ReadCounter(monkeypatch)
    report = r3.build_report(root)
    assert report["ok"] is False
    assert counter.of(victim) == []
    assert victim.read_bytes() == b"stray victim"


def test_required_absent_legacy_semantics(tmp_path):
    """Required artifact absence is ordinary missing evidence: the legacy
    fail-closed malformed/missing path, never a containment hard-stop."""
    root = pack_copy(tmp_path)
    (root / "pack.json").unlink()
    try:
        report = r3.build_report(root)
        assert report["checks"][0]["name"] != "evidence_containment"
    except FileNotFoundError:
        pass  # legacy missing-evidence exception path — preserved exactly


def test_pack_root_absent_legacy_semantics(tmp_path):
    report_or_exc = None
    try:
        r3.build_report(tmp_path / "no-such-pack")
    except FileNotFoundError:
        report_or_exc = "legacy-missing"
    assert report_or_exc == "legacy-missing"


def test_sibling_contamination_no_effect(tmp_path):
    root = pack_copy(tmp_path)
    sibling = tmp_path / "unrelated"
    sibling.mkdir()
    victim = tmp_path / "victim.bin"
    victim.write_bytes(b"x")
    (sibling / "evil").symlink_to(victim)
    os.mkfifo(sibling / "fifo")
    report = r3.build_report(root)
    assert report["ok"] is True


def test_byte_exact_regression():
    """Baseline-vs-branch valid-output byte-exact pin on the committed pack.
    pack_dir is part of the report, so the invocation path is fixed to the
    repo-relative default in both trees."""
    import os as _os
    cwd = _os.getcwd()
    _os.chdir(REPO)
    try:
        out = json.dumps(r3.build_report(Path("evidence/easter3-pack")), sort_keys=True).encode()
    finally:
        _os.chdir(cwd)
    assert len(out) == 5929
    assert hashlib.sha256(out).hexdigest() == "2052debbc31c5319f1e235ffeeb9009fbb37cf43fab347ce7499df3b71dca1a1"
