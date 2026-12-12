"""R3b object/sidecar closure regressions — machine-TV 2-layer, replay sidecar,
menu checklist, noise archive dynamic carrier closure. tmp_path only; the
committed evidence trees are never mutated."""
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import validate_evidence_menu_checklist as mc
import validate_iteration2_replay_sidecar as sc
import validate_machine_tv_instruction_stream_interface as mtv
import validate_noise_byte_recompute as nb

REPO = Path(__file__).resolve().parents[1]
MTV_ARTIFACT = REPO / "evidence/machine-tv-instruction-stream-interface/v0.json"
MTV_PATH = "evidence/machine-tv/producer-instruction-stream.json"
OBJDIGEST = "f76c3bc3c2981ba7610ffb440e94f8a17b23a386f3e28bd955a9469afe2efb59"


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


def mtv_repo(tmp_path):
    root = tmp_path / "repo"
    shutil.copytree(REPO / "evidence/machine-tv", root / "evidence/machine-tv")
    return root


def test_mtv_valid_nonvacuity(monkeypatch):
    counter = ReadCounter(monkeypatch)
    result = mtv.validate(REPO, MTV_ARTIFACT)
    assert result["outcome"] == "verified"
    reads = counter.under(REPO / "evidence/machine-tv")
    assert len(reads) >= 2  # counter observes real stream + object reads


def test_mtv_producer_ref_victim_symlink_never_read(tmp_path, monkeypatch):
    victim = tmp_path / "victim.json"
    victim.write_bytes((REPO / MTV_PATH).read_bytes())
    root = mtv_repo(tmp_path)
    target = root / MTV_PATH
    target.unlink()
    target.symlink_to(victim)
    counter = ReadCounter(monkeypatch)
    result = mtv.validate(root, MTV_ARTIFACT)
    assert result["outcome"] == "not_established"
    assert counter.of(victim) == []
    assert victim.read_bytes() == (REPO / MTV_PATH).read_bytes()


def test_mtv_object_victim_symlink_never_read(tmp_path, monkeypatch):
    victim = tmp_path / "victim.o"
    victim.write_bytes(os.urandom(752))
    root = mtv_repo(tmp_path)
    target = root / "evidence/machine-tv/objects" / f"{OBJDIGEST}.o"
    target.unlink()
    target.symlink_to(victim)
    counter = ReadCounter(monkeypatch)
    result = mtv.validate(root, MTV_ARTIFACT)
    assert result["outcome"] == "not_established"
    assert counter.of(victim) == []
    assert len(victim.read_bytes()) == 752


def test_mtv_object_tree_contamination_zero_object_reads(tmp_path, monkeypatch):
    """Gate ordering regression: object-tree contamination means the object
    artifact bytes are never read — but the producer stream layer is not
    over-gated (independent-tree isolation)."""
    root = mtv_repo(tmp_path)
    objtree = root / "evidence/machine-tv/objects"
    stray = tmp_path / "stray.bin"
    stray.write_bytes(b"x")
    (objtree / "evil.o").symlink_to(stray)
    counter = ReadCounter(monkeypatch)
    result = mtv.validate(root, MTV_ARTIFACT)
    assert result["outcome"] == "not_established"
    objfile = objtree / f"{OBJDIGEST}.o"
    assert counter.of(objfile) == []
    # producer stream read happened — object-tree gate does not over-gate layer 1
    assert counter.of(root / MTV_PATH), "producer stream layer must not be over-gated"


def test_mtv_producer_path_absolute_closure(tmp_path):
    root = mtv_repo(tmp_path)
    doc = json.loads(MTV_ARTIFACT.read_text())
    doc["producer_artifact"]["path"] = "/etc/passwd"
    artifact = tmp_path / "m.json"
    artifact.write_text(json.dumps(doc))
    result = mtv.validate(root, artifact)
    assert result["outcome"] == "not_established"


def test_mtv_producer_path_nonstring_closure(tmp_path):
    root = mtv_repo(tmp_path)
    doc = json.loads(MTV_ARTIFACT.read_text())
    doc["producer_artifact"]["path"] = 42
    artifact = tmp_path / "m.json"
    artifact.write_text(json.dumps(doc))
    assert mtv.validate(root, artifact)["outcome"] == "not_established"


def sidecar_copy(tmp_path):
    root = tmp_path / "sidecar"
    shutil.copytree(REPO / "evidence/round6-75row-rehearsal/sidecar", root)
    return root


def test_sidecar_valid_nonvacuity(tmp_path, monkeypatch):
    root = sidecar_copy(tmp_path)
    counter = ReadCounter(monkeypatch)
    result, code = sc.validate(root)
    assert code == 0 and result["outcome"] == "verified"
    assert len(counter.under(root)) > 3


def test_sidecar_tree_symlink_hardstop_zero_reads(tmp_path, monkeypatch):
    root = sidecar_copy(tmp_path)
    victim = tmp_path / "victim.bin"
    victim.write_bytes(b"victim")
    (root / "witnesses/evil").symlink_to(victim)
    counter = ReadCounter(monkeypatch)
    result, code = sc.validate(root)
    assert code == 1 and result["outcome"] == "not_established"
    assert counter.under(root) == []
    assert counter.of(victim) == []
    assert victim.read_bytes() == b"victim"


def test_sidecar_root_symlink_lexical_binding(tmp_path, monkeypatch):
    """Capture/evidence root binding is lexical: a symlinked sidecar root is
    contamination, never silently resolved through (.resolve() would erase
    the symlink identity)."""
    real = sidecar_copy(tmp_path)
    link = tmp_path / "linked"
    link.symlink_to(real)
    counter = ReadCounter(monkeypatch)
    _result, code = sc.validate(link)
    assert code == 1
    assert counter.under(real) == []


def test_sidecar_fifo_no_hang(tmp_path, monkeypatch):
    root = sidecar_copy(tmp_path)
    os.mkfifo(root / "witnesses/trap")
    counter = ReadCounter(monkeypatch)
    _result, code = sc.validate(root)
    assert code == 1
    assert counter.under(root) == []


def test_sidecar_pin_path_traversal_victim_never_read(tmp_path, monkeypatch):
    victim = tmp_path / "victim.bin"
    victim.write_bytes(b"outside")
    root = sidecar_copy(tmp_path)
    doc = json.loads((root / "REPLAY_SIDECAR.json").read_text())
    doc["executor"]["path"] = "../../victim.bin"
    (root / "REPLAY_SIDECAR.json").write_text(json.dumps(doc, sort_keys=True))
    counter = ReadCounter(monkeypatch)
    _result, code = sc.validate(root)
    assert code == 1
    assert counter.of(victim) == []
    assert victim.read_bytes() == b"outside"


def test_sidecar_pin_path_absolute_victim_never_read(tmp_path, monkeypatch):
    victim = tmp_path / "victim.bin"
    victim.write_bytes(b"outside")
    root = sidecar_copy(tmp_path)
    doc = json.loads((root / "REPLAY_SIDECAR.json").read_text())
    doc["executor"]["path"] = str(victim)
    (root / "REPLAY_SIDECAR.json").write_text(json.dumps(doc, sort_keys=True))
    counter = ReadCounter(monkeypatch)
    _result, code = sc.validate(root)
    assert code == 1
    assert counter.of(victim) == []


def test_sidecar_pin_path_nonstring(tmp_path):
    root = sidecar_copy(tmp_path)
    doc = json.loads((root / "REPLAY_SIDECAR.json").read_text())
    doc["executor"]["path"] = 7
    (root / "REPLAY_SIDECAR.json").write_text(json.dumps(doc, sort_keys=True))
    _result, code = sc.validate(root)
    assert code == 1


def write_checklist(root, bundle_path="bundle"):
    bundle = root / "bundle"
    bundle.mkdir(parents=True, exist_ok=True)
    (bundle / "PINNED_SOURCE.json").write_text("{}")
    digest = hashlib.sha256(b"{}").hexdigest()
    doc = {
        "schema": mc.SCHEMA,
        "subject": {"bundle_path": bundle_path, "bundle_pin_sha256": digest, "plan_digest": "1" * 64},
        "checks": [{"id": "digest", "evidence_class": "digest_integrity", "status": "verified", "evidence_reference": "x", "notes": ""}],
        "boundary": mc.BOUNDARY,
    }
    (root / "EVIDENCE_MENU_CHECKLIST.json").write_text(json.dumps(doc, sort_keys=True))
    return doc


def test_checklist_valid_nonvacuity(tmp_path, monkeypatch):
    write_checklist(tmp_path)
    counter = ReadCounter(monkeypatch)
    result, code = mc.validate(tmp_path)
    assert code == 0 and result["outcome"] == "verified"
    assert len(counter.under(tmp_path)) >= 2


def test_checklist_tree_symlink_hardstop(tmp_path, monkeypatch):
    write_checklist(tmp_path)
    victim = tmp_path.parent / "victim-outside.bin"
    victim.write_bytes(b"x")
    (tmp_path / "evil").symlink_to(victim)
    counter = ReadCounter(monkeypatch)
    _result, code = mc.validate(tmp_path)
    assert code == 1
    assert counter.under(tmp_path) == []
    assert counter.of(victim) == []


def test_checklist_bundle_path_traversal_victim(tmp_path, monkeypatch):
    victim_dir = tmp_path / "outside"
    victim_dir.mkdir()
    pinfile = victim_dir / "PINNED_SOURCE.json"
    pinfile.write_text("{}")
    write_checklist(tmp_path / "tree", bundle_path="../outside")
    counter = ReadCounter(monkeypatch)
    _result, code = mc.validate(tmp_path / "tree")
    assert code == 1
    assert counter.of(pinfile) == []


def test_checklist_bundle_path_absolute_victim(tmp_path, monkeypatch):
    victim_dir = tmp_path / "outside"
    victim_dir.mkdir()
    pinfile = victim_dir / "PINNED_SOURCE.json"
    pinfile.write_text("{}")
    write_checklist(tmp_path / "tree", bundle_path=str(victim_dir))
    counter = ReadCounter(monkeypatch)
    _result, code = mc.validate(tmp_path / "tree")
    assert code == 1
    assert counter.of(pinfile) == []


def test_checklist_bundle_pin_symlink_victim(tmp_path, monkeypatch):
    victim = tmp_path / "victim-pin.json"
    victim.write_text("{}")
    write_checklist(tmp_path / "tree")
    tree = tmp_path / "tree"
    (tree / "bundle/PINNED_SOURCE.json").unlink()
    (tree / "bundle/PINNED_SOURCE.json").symlink_to(victim)
    counter = ReadCounter(monkeypatch)
    _result, code = mc.validate(tree)
    assert code == 1
    assert counter.of(victim) == []


def test_checklist_fifo_no_hang(tmp_path, monkeypatch):
    write_checklist(tmp_path)
    os.mkfifo(tmp_path / "trap")
    counter = ReadCounter(monkeypatch)
    _result, code = mc.validate(tmp_path)
    assert code == 1
    assert counter.under(tmp_path) == []


def noise_copy(tmp_path):
    root = tmp_path / "repo"
    shutil.copytree(REPO / "evidence/noise-byte-recompute", root / "evidence/noise-byte-recompute")
    return root


def noise_validate(root):
    return nb.validate(root, REPO / "metrics/noise-byte-recompute/v0.json")


def test_noise_valid_nonvacuity(monkeypatch):
    counter = ReadCounter(monkeypatch)
    result = nb.validate(REPO, REPO / "metrics/noise-byte-recompute/v0.json")
    assert result["outcome"] == "verified"
    assert len(counter.under(REPO / "evidence/noise-byte-recompute")) > 5


def test_noise_archive_key_traversal_victim_never_read(tmp_path, monkeypatch):
    victim = tmp_path / "victim.tar.gz"
    victim.write_bytes(b"outside")
    root = noise_copy(tmp_path)
    manifest = root / "evidence/noise-byte-recompute/manifest.json"
    doc = json.loads(manifest.read_text())
    key = next(iter(doc["archives"]))
    doc["archives"]["../victim.tar.gz"] = doc["archives"].pop(key)
    manifest.write_text(json.dumps(doc, sort_keys=True))
    counter = ReadCounter(monkeypatch)
    result = noise_validate(root)
    assert result["outcome"] == "not_established"
    assert counter.of(victim) == []
    assert victim.read_bytes() == b"outside"


def test_noise_archive_key_absolute_victim_never_read(tmp_path, monkeypatch):
    victim = tmp_path / "victim.tar.gz"
    victim.write_bytes(b"outside")
    root = noise_copy(tmp_path)
    manifest = root / "evidence/noise-byte-recompute/manifest.json"
    doc = json.loads(manifest.read_text())
    key = next(iter(doc["archives"]))
    doc["archives"][str(victim)] = doc["archives"].pop(key)
    manifest.write_text(json.dumps(doc, sort_keys=True))
    counter = ReadCounter(monkeypatch)
    result = noise_validate(root)
    assert result["outcome"] == "not_established"
    assert counter.of(victim) == []


def test_noise_archive_target_symlink_victim_never_read(tmp_path, monkeypatch):
    victim = tmp_path / "victim.tar.gz"
    victim.write_bytes(b"outside")
    root = noise_copy(tmp_path)
    target = root / "evidence/noise-byte-recompute/post-noise-batch-remeasurement.tar.gz"
    target.unlink()
    target.symlink_to(victim)
    counter = ReadCounter(monkeypatch)
    result = noise_validate(root)
    assert result["outcome"] == "not_established"
    assert counter.of(victim) == []
    assert victim.read_bytes() == b"outside"


def test_noise_archive_key_differing_victim_symlink_no_pass(tmp_path, monkeypatch):
    """Byte-differing victim: even if attacker-controlled bytes differ from
    the real archive, symlinked carriers never reach a read — no pass."""
    victim = tmp_path / "victim.tar.gz"
    victim.write_bytes(os.urandom(4096))
    root = noise_copy(tmp_path)
    target = root / "evidence/noise-byte-recompute/type-context-remeasurement.tar.gz"
    target.unlink()
    target.symlink_to(victim)
    counter = ReadCounter(monkeypatch)
    result = noise_validate(root)
    assert result["outcome"] == "not_established"
    assert counter.of(victim) == []


def test_byte_exact_regression():
    """Baseline-vs-branch valid-output byte-exact pin: the concatenated
    canonical outputs of all four validators on committed evidence."""
    sys.path.insert(0, str(REPO / "scripts"))
    out = b""

    def j(x):
        return json.dumps(x, sort_keys=True).encode()

    for artifact in ("v0.json", "v0-load.json", "v0-max.json", "v0-mul.json"):
        out += j(mtv.validate(REPO, REPO / "evidence/machine-tv-instruction-stream-interface" / artifact))
    for rd in ("iteration2-round3", "iteration2-round4"):
        result, code = mc.validate(REPO / "evidence/adoption-rehearsals" / rd)
        out += j(result) + bytes([code])
    result, code = sc.validate(REPO / "evidence/round6-75row-rehearsal/sidecar")
    out += j(result) + bytes([code])
    out += j(nb.validate(REPO, REPO / "metrics/noise-byte-recompute/v0.json"))
    assert len(out) == 5434
    assert hashlib.sha256(out).hexdigest() == "447dcf73b6a880575e902c3ce631ae7b335b471cd453d2ef96cc1a20a9f99c8c"
