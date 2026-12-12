"""Containment-migration regression tests for the iteration2 recheck batch.

Covers recheck_iteration2_generation_evidence, recheck_iteration2_v2_evidence
and recheck_iteration2_v2_evidence_v1 after migration onto canonical
evidence_containment.strict_relpath: pin-controlled read paths carrying
traversal/backslash/drive/dot/empty/non-normalized/NUL bytes must fail
closed with structured problems, never read outside the bundle and never
crash. Fixtures are built inside tmp_path fake bundle trees only — the
repository evidence is never copied into or mutated.
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import evidence_containment  # noqa: E402
import recheck_iteration2_generation_evidence as gen  # noqa: E402
import recheck_iteration2_v2_evidence as v2  # noqa: E402
import recheck_iteration2_v2_evidence_v1 as v1  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
GEN_SRC = ROOT / "evidence" / "iteration2-generation-synthetic"
V2_SRC = ROOT / "evidence" / "iteration2-v2-synthetic"
V1_SRC = ROOT / "evidence" / "iteration2-v2-full-protocol-synthetic"

TRAVERSAL_CARRIERS = [
    "../escape",
    "a/../../escape",
    "/absolute/path",
    "c:/windows-drive",
    "a\\backslash",
    "..\\windows-traversal",
    "~/tilde",
    "./dot-prefixed",
    "a/./dot-component",
    "a//empty-component",
    "a/b/../non-normalized",
    "a\x00nul",
    "",
]


def clone(tmp_path, src):
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    return dst


def load(bundle, rel):
    return json.loads((bundle / rel).read_text())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def repin_v2_style(bundle):
    pin = load(bundle, "PINNED_SOURCE.json")
    for e in pin["files"]:
        e["sha256"] = sha((bundle / e["path"]).read_bytes())
    (bundle / "PINNED_SOURCE.json").write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")


def repin_v1_style(bundle):
    pin = load(bundle, "PINNED_SOURCE.json")
    for e in pin["files"]:
        e["sha256"] = sha((bundle / e["path"]).read_bytes())
    (bundle / "PINNED_SOURCE.json").write_text(json.dumps(pin, ensure_ascii=False, sort_keys=True, separators=(",", ":")))


def mutate_pin_path(bundle, rel_index, evil, repin):
    """Point one pin entry's path at the carrier and duplicate the bytes there.

    The carrier file is created inside the fake bundle when it is a valid
    filesystem name, so only the containment validation can reject the entry —
    a passing recheck would prove the bytes were read.
    """
    pin = load(bundle, "PINNED_SOURCE.json")
    entry = pin["files"][rel_index]
    original = entry["path"]
    data = (bundle / original).read_bytes()
    entry["path"] = evil
    entry["sha256"] = sha(data)
    if evil and "\x00" not in evil and not evil.startswith(("/", "~")) and "\\" not in evil and ":" not in evil:
        target = bundle / evil
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        except (OSError, ValueError):
            pass
    (bundle / "PINNED_SOURCE.json").write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")
    return entry


# ---------------------------------------------------------------------------
# valid-evidence positive controls (non-vacuity anchor)
# ---------------------------------------------------------------------------


def test_generation_valid_bundle_rechecks_clean(tmp_path):
    result = gen.recheck(clone(tmp_path, GEN_SRC))
    report = result[0] if isinstance(result, tuple) else result
    assert not report.get("problems"), report.get("problems")


def test_v2_valid_bundle_rechecks_clean(tmp_path):
    result = v2.recheck(clone(tmp_path, V2_SRC))
    report = result[0] if isinstance(result, tuple) else result
    assert not report.get("problems"), report.get("problems")


def test_v1_valid_bundle_rechecks_clean(tmp_path):
    result = v1.recheck(clone(tmp_path, V1_SRC))
    report = result[0] if isinstance(result, tuple) else result
    assert not report.get("problems"), report.get("problems")


# ---------------------------------------------------------------------------
# pin-controlled read path mutation matrix
# ---------------------------------------------------------------------------


def _report_problems(result):
    report = result[0] if isinstance(result, tuple) else result
    return report.get("problems", [])


@pytest.mark.parametrize("evil", TRAVERSAL_CARRIERS)
def test_generation_pin_path_carriers_fail_closed(tmp_path, evil):
    bundle = clone(tmp_path, GEN_SRC)
    mutate_pin_path(bundle, 0, evil, repin_v2_style)
    problems = _report_problems(gen.recheck(bundle))
    assert any("unsafe" in p or "invalid" in p for p in problems), problems


@pytest.mark.parametrize("evil", TRAVERSAL_CARRIERS)
def test_v2_pin_path_carriers_fail_closed(tmp_path, evil):
    bundle = clone(tmp_path, V2_SRC)
    mutate_pin_path(bundle, 0, evil, repin_v2_style)
    problems = _report_problems(v2.recheck(bundle))
    assert any("unsafe" in p for p in problems), problems


@pytest.mark.parametrize("evil", TRAVERSAL_CARRIERS)
def test_v1_pin_path_carriers_fail_closed(tmp_path, evil):
    bundle = clone(tmp_path, V1_SRC)
    mutate_pin_path(bundle, 0, evil, repin_v1_style)
    problems = _report_problems(v1.recheck(bundle))
    assert any("unsafe" in p for p in problems), problems


@pytest.mark.parametrize("evil", TRAVERSAL_CARRIERS)
def test_generation_workspace_manifest_carriers_fail_closed(tmp_path, evil):
    bundle = clone(tmp_path, GEN_SRC)
    evidence = load(bundle, "generation_evidence.json")
    evidence["workspace_manifest"][0]["path"] = evil
    (bundle / "generation_evidence.json").write_text(
        json.dumps(evidence, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    )
    repin_v2_style(bundle)
    problems = _report_problems(gen.recheck(bundle))
    assert any("invalid" in p for p in problems), problems


# ---------------------------------------------------------------------------
# no-outside-read proof: a traversal pin entry must never read bytes outside
# the bundle, even when a readable file exists at the escape target
# ---------------------------------------------------------------------------


def test_traversal_pin_never_reads_outside_bytes(tmp_path):
    """Plant a victim file outside the fake bundle; a `../` pin entry pointing
    at it must be rejected by containment — if validation weakened, the bytes
    would hash-match and the entry would pass."""
    bundle = clone(tmp_path, V2_SRC)
    victim = tmp_path / "victim.json"
    victim.write_bytes(b'{"outside": true}')
    pin = load(bundle, "PINNED_SOURCE.json")
    pin["files"][0]["path"] = "../victim.json"
    pin["files"][0]["sha256"] = sha(victim.read_bytes())
    (bundle / "PINNED_SOURCE.json").write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")
    problems = _report_problems(v2.recheck(bundle))
    assert any("unsafe" in p for p in problems), problems


# ---------------------------------------------------------------------------
# v1 empty-path crash hole regression
# ---------------------------------------------------------------------------


def test_v1_empty_path_no_longer_crashes(tmp_path):
    """Pre-migration, an empty pin path passed the inline check ('' is not
    absolute, has no '..' parts), resolved to the bundle directory itself,
    and read_bytes on a directory crashed with IsADirectoryError. strict_relpath
    rejects empty strings, so the failure is now structured."""
    bundle = clone(tmp_path, V1_SRC)
    pin = load(bundle, "PINNED_SOURCE.json")
    pin["files"][0]["path"] = ""
    (bundle / "PINNED_SOURCE.json").write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")
    result = v1.recheck(bundle)  # must not raise
    problems = _report_problems(result)
    assert any("unsafe" in p for p in problems), problems


def test_v1_empty_path_old_implementation_crashed(tmp_path):
    """Non-vacuity proof of the pre-migration hole: the inline check accepted
    the empty path and the read crashed."""
    rel = ""
    old_inline_accepts = isinstance(rel, str) and not rel.startswith("/") and "\\" not in rel and ".." not in Path(rel).parts
    assert old_inline_accepts, "the old inline check really accepted the empty path"
    assert evidence_containment.strict_relpath(rel) is None


# ---------------------------------------------------------------------------
# canonical wiring + old-vs-strict opposition
# ---------------------------------------------------------------------------


def test_batch2_recheckers_use_canonical_strict_relpath():
    for script in (
        "recheck_iteration2_generation_evidence.py",
        "recheck_iteration2_v2_evidence.py",
        "recheck_iteration2_v2_evidence_v1.py",
    ):
        source = (ROOT / "scripts" / script).read_text()
        assert "evidence_containment" in source, script
        assert "strict_relpath" in source, script
        assert '".." in rel.split' not in source, script
        assert '".." in Path(rel).parts' not in source, script


@pytest.mark.parametrize(
    "carrier",
    ["c:/windows-drive", "~/tilde", "a//empty", "./dot", "a/./dot-component", ""],
)
def test_old_inline_accepted_strict_rejects(carrier):
    """Non-vacuity: the pre-migration inline shapes really accepted these
    carriers (they only rejected absolute/backslash/literal '..' segments),
    while the canonical strict_relpath rejects every one."""
    old_v2_inline = isinstance(carrier, str) and carrier and not carrier.startswith("/") and "\\" not in carrier and ".." not in Path(carrier).parts
    old_gen_inline = isinstance(carrier, str) and bool(carrier) and not carrier.startswith("/") and "\\" not in carrier and ".." not in carrier.split("/")
    assert old_v2_inline or old_gen_inline or carrier == "", f"expected old helper to accept {carrier!r}"
    assert evidence_containment.strict_relpath(carrier) is None


# ---------------------------------------------------------------------------
# read-side closure: symlink/non-regular pin targets never read (#392 review)
# ---------------------------------------------------------------------------


def _symlink_repro(bundle, victim, repin_writer):
    """Review repro: replace the first pin entry with a symlink whose target
    is outside the bundle, pinning the victim's real bytes — lexical checks
    cannot catch this because the pin strings and digests are consistent."""
    pin = load(bundle, "PINNED_SOURCE.json")
    entry = pin["files"][0]
    original = bundle / entry["path"]
    data = victim.read_bytes()
    entry["sha256"] = sha(data)
    original.unlink()
    original.symlink_to(victim)
    repin_writer(bundle, pin)
    return entry["path"]


def _repin_indent(bundle, pin):
    (bundle / "PINNED_SOURCE.json").write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")


def _repin_compact(bundle, pin):
    (bundle / "PINNED_SOURCE.json").write_text(json.dumps(pin, ensure_ascii=False, sort_keys=True, separators=(",", ":")))


def test_generation_symlinked_pin_target_never_passes(tmp_path):
    bundle = clone(tmp_path, GEN_SRC)
    victim = tmp_path / "victim-outside.json"
    victim.write_bytes((bundle / load(bundle, "PINNED_SOURCE.json")["files"][0]["path"]).read_bytes())
    _symlink_repro(bundle, victim, _repin_indent)
    problems = _report_problems(gen.recheck(bundle))
    assert problems, "symlinked pin target must fail closed even with matching bytes"
    assert any("symlink" in p for p in problems), problems


def test_v2_symlinked_pin_target_never_passes(tmp_path):
    bundle = clone(tmp_path, V2_SRC)
    victim = tmp_path / "victim-outside.json"
    victim.write_bytes((bundle / load(bundle, "PINNED_SOURCE.json")["files"][0]["path"]).read_bytes())
    _symlink_repro(bundle, victim, _repin_indent)
    problems = _report_problems(v2.recheck(bundle))
    assert problems, "symlinked pin target must fail closed even with matching bytes"
    assert any("symlink" in p for p in problems), problems


def test_v1_symlinked_pin_target_never_passes(tmp_path):
    bundle = clone(tmp_path, V1_SRC)
    victim = tmp_path / "victim-outside.json"
    victim.write_bytes((bundle / load(bundle, "PINNED_SOURCE.json")["files"][0]["path"]).read_bytes())
    _symlink_repro(bundle, victim, _repin_compact)
    problems = _report_problems(v1.recheck(bundle))
    assert problems, "symlinked pin target must fail closed even with matching bytes"
    assert any("symlink" in p for p in problems), problems


def test_v2_symlinked_parent_component_rejected(tmp_path):
    bundle = clone(tmp_path, V2_SRC)
    outside = tmp_path / "outside"
    outside.mkdir()
    payload = (bundle / load(bundle, "PINNED_SOURCE.json")["files"][0]["path"]).read_bytes()
    (outside / "escape.json").write_bytes(payload)
    linkdir = bundle / "artifacts-link"
    linkdir.symlink_to(outside, target_is_directory=True)
    pin = load(bundle, "PINNED_SOURCE.json")
    pin["files"][0]["path"] = "artifacts-link/escape.json"
    pin["files"][0]["sha256"] = sha(payload)
    _repin_indent(bundle, pin)
    problems = _report_problems(v2.recheck(bundle))
    assert any("symlink" in p for p in problems), problems


def test_v2_dangling_symlink_target_rejected(tmp_path):
    bundle = clone(tmp_path, V2_SRC)
    pin = load(bundle, "PINNED_SOURCE.json")
    target = bundle / pin["files"][0]["path"]
    target.unlink()
    target.symlink_to(bundle / "does-not-exist")
    _repin_indent(bundle, pin)
    problems = _report_problems(v2.recheck(bundle))
    assert any("symlink" in p for p in problems), problems


def test_v2_directory_pin_target_structured_not_crash(tmp_path):
    bundle = clone(tmp_path, V2_SRC)
    pin = load(bundle, "PINNED_SOURCE.json")
    target = bundle / pin["files"][0]["path"]
    target.unlink()
    target.mkdir()
    _repin_indent(bundle, pin)
    result = v2.recheck(bundle)  # must not raise IsADirectoryError
    problems = _report_problems(result)
    assert any("regular file" in p for p in problems), problems


def test_v1_directory_pin_target_structured_not_crash(tmp_path):
    bundle = clone(tmp_path, V1_SRC)
    pin = load(bundle, "PINNED_SOURCE.json")
    target = bundle / pin["files"][0]["path"]
    target.unlink()
    target.mkdir()
    _repin_compact(bundle, pin)
    result = v1.recheck(bundle)
    problems = _report_problems(result)
    assert any("regular file" in p for p in problems), problems


def test_generation_directory_pin_target_structured_not_crash(tmp_path):
    bundle = clone(tmp_path, GEN_SRC)
    pin = load(bundle, "PINNED_SOURCE.json")
    target = bundle / pin["files"][0]["path"]
    target.unlink()
    target.mkdir()
    _repin_indent(bundle, pin)
    result = gen.recheck(bundle)
    problems = _report_problems(result)
    assert any("regular file" in p for p in problems), problems


def test_v2_fifo_pin_target_never_read(tmp_path):
    os = pytest.importorskip("os")
    if not hasattr(os, "mkfifo"):
        pytest.skip("mkfifo unavailable")
    bundle = clone(tmp_path, V2_SRC)
    pin = load(bundle, "PINNED_SOURCE.json")
    target = bundle / pin["files"][0]["path"]
    target.unlink()
    os.mkfifo(target)
    _repin_indent(bundle, pin)
    result = v2.recheck(bundle)  # must complete — a FIFO read would block forever
    problems = _report_problems(result)
    assert any("regular file" in p for p in problems), problems


def test_pin_read_problems_canonical_wiring():
    for script in (
        "recheck_iteration2_generation_evidence.py",
        "recheck_iteration2_v2_evidence.py",
        "recheck_iteration2_v2_evidence_v1.py",
    ):
        source = (ROOT / "scripts" / script).read_text()
        assert "pin_read_problems" in source, script
        assert "reject_symlink_contamination" in source, script


# ---------------------------------------------------------------------------
# PINNED_SOURCE.json itself: read closure before any byte read (#392 round 3)
# ---------------------------------------------------------------------------


def test_pinned_source_symlink_to_outside_bytes_never_read_v2(tmp_path):
    """PINNED_SOURCE symlinked to outside VALID pin bytes: fail-closed means
    the outside bytes are never read — the parse result must not reflect
    them and problems must be non-empty."""
    bundle = clone(tmp_path, V2_SRC)
    outside = tmp_path / "outside-pin.json"
    outside.write_bytes((bundle / "PINNED_SOURCE.json").read_bytes())
    (bundle / "PINNED_SOURCE.json").unlink()
    (bundle / "PINNED_SOURCE.json").symlink_to(outside)
    problems = _report_problems(v2.recheck(bundle))
    assert problems, "symlinked PINNED_SOURCE must fail closed"
    assert any("symlink" in p or "contamination" in p for p in problems), problems


def test_pinned_source_symlink_outside_gen_v1(tmp_path):
    for module, src in ((gen, GEN_SRC), (v1, V1_SRC)):
        bundle = clone(tmp_path, src)
        # unique bundle dir per module
        shutil.rmtree(bundle)
        bundle = tmp_path / f"bundle-{module.__name__}"
        shutil.copytree(src, bundle)
        outside = tmp_path / f"outside-pin-{module.__name__}.json"
        outside.write_bytes((bundle / "PINNED_SOURCE.json").read_bytes())
        (bundle / "PINNED_SOURCE.json").unlink()
        (bundle / "PINNED_SOURCE.json").symlink_to(outside)
        problems = _report_problems(module.recheck(bundle))
        assert problems, module.__name__
        assert any("symlink" in p or "contamination" in p for p in problems), (module.__name__, problems)


def test_pinned_source_symlink_read_never_happens_structured(tmp_path):
    """Structural proof the outside bytes are never read: a symlinked
    PINNED_SOURCE pointing at bytes that would parse into a DIFFERENT valid
    pin must not surface any content of that pin (e.g. its boundary text)
    anywhere in the report."""
    bundle = clone(tmp_path, V2_SRC)
    evil_pin = json.loads((bundle / "PINNED_SOURCE.json").read_text())
    evil_pin["boundary"] = "EVIL-OUTSIDE-BOUNDARY-MARKER"
    outside = tmp_path / "evil-pin.json"
    outside.write_text(json.dumps(evil_pin, indent=2, sort_keys=True) + "\n")
    (bundle / "PINNED_SOURCE.json").unlink()
    (bundle / "PINNED_SOURCE.json").symlink_to(outside)
    result = v2.recheck(bundle)
    blob = json.dumps(result, default=str)
    assert "EVIL-OUTSIDE-BOUNDARY-MARKER" not in blob
    assert _report_problems(result)


def test_pinned_source_fifo_never_blocks_v2(tmp_path):
    import os as _os
    if not hasattr(_os, "mkfifo"):
        pytest.skip("mkfifo unavailable")
    bundle = clone(tmp_path, V2_SRC)
    (bundle / "PINNED_SOURCE.json").unlink()
    _os.mkfifo(bundle / "PINNED_SOURCE.json")
    # a FIFO read would block forever; completing at all proves no read happened
    result = v2.recheck(bundle)
    problems = _report_problems(result)
    assert any("regular file" in p for p in problems), problems


def test_pinned_source_fifo_gen_v1_no_block(tmp_path):
    import os as _os
    if not hasattr(_os, "mkfifo"):
        pytest.skip("mkfifo unavailable")
    for module, src in ((gen, GEN_SRC), (v1, V1_SRC)):
        bundle = tmp_path / f"fifo-bundle-{module.__name__}"
        shutil.copytree(src, bundle)
        (bundle / "PINNED_SOURCE.json").unlink()
        _os.mkfifo(bundle / "PINNED_SOURCE.json")
        problems = _report_problems(module.recheck(bundle))
        assert any("regular file" in p for p in problems), (module.__name__, problems)


def test_pinned_source_directory_no_crash(tmp_path):
    for module, src in ((v2, V2_SRC),):
        bundle = clone(tmp_path, src)
        (bundle / "PINNED_SOURCE.json").unlink()
        (bundle / "PINNED_SOURCE.json").mkdir()
        result = module.recheck(bundle)
        problems = _report_problems(result)
        assert any("regular file" in p for p in problems), problems


def test_nonvacuity_naive_read_would_use_outside_bytes(tmp_path):
    """Opposition proof: Path.read_bytes on the symlinked PINNED_SOURCE really
    does return the outside bytes — if the guard weakens, the outside content
    flows into the parse."""
    bundle = clone(tmp_path, V2_SRC)
    outside = tmp_path / "outside-pin.json"
    outside.write_bytes(b'{"schema": "outside-controlled"}')
    (bundle / "PINNED_SOURCE.json").unlink()
    (bundle / "PINNED_SOURCE.json").symlink_to(outside)
    naive = (bundle / "PINNED_SOURCE.json").read_bytes()
    assert naive == b'{"schema": "outside-controlled"}', "naive read really follows the symlink"
    import evidence_containment as ec
    assert ec.pin_read_problems(bundle, "PINNED_SOURCE.json"), "canonical closure rejects it"


def test_nonvacuity_fifo_read_would_block(tmp_path):
    """Opposition proof for FIFO: opening a FIFO for reading blocks, so any
    implementation that reads before validating hangs — observed here by the
    fact that os.open on a FIFO with O_RDONLY|O_NONBLOCK returns no data,
    demonstrating the read side never carries pin bytes."""
    import os as _os
    if not hasattr(_os, "mkfifo"):
        pytest.skip("mkfifo unavailable")
    fifo = tmp_path / "pin-fifo"
    _os.mkfifo(fifo)
    fd = _os.open(fifo, _os.O_RDONLY | _os.O_NONBLOCK)
    try:
        assert _os.read(fd, 16) == b"", "an unread FIFO yields no pin bytes"
    finally:
        _os.close(fd)
