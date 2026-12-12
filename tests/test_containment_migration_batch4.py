"""Containment-migration regression tests for the _is_stable_relative_path
family batch 4 (direct recheckers): recheck_refinement_candidates,
recheck_replacement_measurement, recheck_reqlinked_validation.

Migrated onto canonical strict_relpath + pin_read_problems read closure, with
the lane-specific first-component blocklist preserved as a separate condition.
spec_validation_boundary.py is deliberately out of scope (dependency ripple).
All fixtures live in tmp_path fake bundle trees only.
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import evidence_containment as ec  # noqa: E402
import recheck_refinement_candidates as rc  # noqa: E402
import recheck_replacement_measurement as rm  # noqa: E402
import recheck_reqlinked_validation as rq  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RC_SRC = ROOT / "evidence" / "refinement-candidates"
RM_SRC = ROOT / "evidence" / "replacement-measurement"
RQ_SRC = ROOT / "evidence" / "reqlinked-validation"

MODULES = (
    (rc, RC_SRC),
    (rm, RM_SRC),
    (rq, RQ_SRC),
)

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


def clone(tmp_path, src, name="bundle"):
    dst = tmp_path / name
    shutil.copytree(src, dst)
    return dst


def load(bundle, rel):
    return json.loads((bundle / rel).read_text())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_pin(bundle, pin):
    (bundle / "PINNED_SOURCE.json").write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")


# ---------------------------------------------------------------------------
# valid-evidence positive controls
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("module,src", MODULES, ids=["refinement", "replacement", "reqlinked"])
def test_valid_bundle_unchanged(tmp_path, module, src):
    report = module.run(clone(tmp_path, src))
    assert not report["top_level_problems"], report["top_level_problems"]


# ---------------------------------------------------------------------------
# lane blocklist responsibility split
# ---------------------------------------------------------------------------


def test_blocklist_first_components_still_rejected_batch4():
    for blocked in ("tmp/evidence/x.json", "var/lib/x.json", "run/x.json", "home/user/x.json", "Users/x.json"):
        assert ec.strict_relpath(blocked) is not None, f"strict must accept {blocked!r} (lexically valid)"
        for module, _ in MODULES:
            assert module._is_stable_relative_path(blocked) is False, (module.__name__, blocked)


def test_strict_carriers_rejected_before_blocklist_batch4():
    for carrier in TRAVERSAL_CARRIERS:
        assert ec.strict_relpath(carrier) is None
        for module, _ in MODULES:
            assert module._is_stable_relative_path(carrier) is False
    for module, _ in MODULES:
        assert module._is_stable_relative_path("scenarios/lane/report.json") is True


def test_old_inline_accepted_strict_rejects_batch4():
    def old_inline(value):
        if not isinstance(value, str) or not value:
            return False
        if value.startswith("/") or "\\" in value or (len(value) > 1 and value[1] == ":"):
            return False
        parts = value.split("/")
        if ".." in parts:
            return False
        return parts[0] not in {"tmp", "var", "run", "home", "Users"}

    for carrier in ("~/tilde", "a//empty", "./dot", "a/./dot-component"):
        assert old_inline(carrier), f"old inline really accepted {carrier!r}"
        assert ec.strict_relpath(carrier) is None


# ---------------------------------------------------------------------------
# pin-controlled read path mutation matrix
# ---------------------------------------------------------------------------


def _mutate_first_pin_path(bundle, evil):
    pin = load(bundle, "PINNED_SOURCE.json")
    entry = pin["files"][0]
    data = (bundle / entry["path"]).read_bytes()
    entry["path"] = evil
    entry["sha256"] = sha(data)
    write_pin(bundle, pin)


@pytest.mark.parametrize("module,src", MODULES, ids=["refinement", "replacement", "reqlinked"])
@pytest.mark.parametrize("evil", TRAVERSAL_CARRIERS)
def test_pin_carriers_fail_closed_batch4(tmp_path, module, src, evil):
    bundle = clone(tmp_path, src)
    _mutate_first_pin_path(bundle, evil)
    report = module.run(bundle)
    assert report["top_level_problems"], f"{module.__name__} carrier {evil!r} must fail closed"
    assert "not a strict contained POSIX relpath" in json.dumps(report["top_level_problems"]) or \
        "not a stable repo-relative reference" in json.dumps(report["top_level_problems"]), \
        json.dumps(report["top_level_problems"])[:300]


# ---------------------------------------------------------------------------
# symlinked pin target with byte-identical victim content never passes
# ---------------------------------------------------------------------------


def _symlink_repro(bundle):
    victim = bundle.parent / f"victim-outside-{bundle.name}.bin"
    pin = load(bundle, "PINNED_SOURCE.json")
    entry = pin["files"][0]
    target = bundle / entry["path"]
    victim.write_bytes(target.read_bytes())
    entry["sha256"] = sha(victim.read_bytes())
    target.unlink()
    target.symlink_to(victim)
    write_pin(bundle, pin)


@pytest.mark.parametrize("module,src", MODULES, ids=["refinement", "replacement", "reqlinked"])
def test_symlinked_pin_never_passes_batch4(tmp_path, module, src):
    bundle = clone(tmp_path, src)
    _symlink_repro(bundle)
    report = module.run(bundle)
    assert report["status"] == "fail"
    blob = json.dumps(report["top_level_problems"])
    assert "symlink" in blob, blob[:300]


# ---------------------------------------------------------------------------
# non-regular pin targets structured, never crashing/blocking
# ---------------------------------------------------------------------------


def _replace_first_pin_with(bundle, maker):
    pin = load(bundle, "PINNED_SOURCE.json")
    target = bundle / pin["files"][0]["path"]
    target.unlink()
    maker(target)
    write_pin(bundle, pin)


@pytest.mark.parametrize("module,src", MODULES, ids=["refinement", "replacement", "reqlinked"])
def test_directory_pin_no_crash_batch4(tmp_path, module, src):
    bundle = clone(tmp_path, src)
    _replace_first_pin_with(bundle, lambda t: t.mkdir())
    report = module.run(bundle)
    assert report["status"] == "fail"


def test_fifo_pin_never_blocks_batch4(tmp_path):
    import os as _os
    if not hasattr(_os, "mkfifo"):
        pytest.skip("mkfifo unavailable")
    for module, src in MODULES:
        bundle = clone(tmp_path, src, name=f"fifo-{module.__name__}")
        _replace_first_pin_with(bundle, lambda t: _os.mkfifo(t))
        result = module.run(bundle)  # completing at all proves no blocking read
        blob = json.dumps(result, default=str)
        assert "regular file" in blob or "non-regular" in blob, (module.__name__, blob[:200])


# ---------------------------------------------------------------------------
# PINNED_SOURCE itself: never read when contaminated or non-regular
# ---------------------------------------------------------------------------


def test_pinned_source_symlink_outside_never_read_batch4(tmp_path):
    for module, src in MODULES:
        bundle = clone(tmp_path, src, name=f"ps-{module.__name__}")
        outside = tmp_path / f"outside-ps-{module.__name__}.json"
        evil = json.loads((bundle / "PINNED_SOURCE.json").read_text())
        evil["schema"] = "EVIL-OUTSIDE-SCHEMA-MARKER"
        outside.write_text(json.dumps(evil))
        (bundle / "PINNED_SOURCE.json").unlink()
        (bundle / "PINNED_SOURCE.json").symlink_to(outside)
        result = module.run(bundle)
        blob = json.dumps(result, default=str)
        assert "EVIL-OUTSIDE-SCHEMA-MARKER" not in blob, module.__name__
        assert "symlink" in blob or "contamination" in blob, (module.__name__, blob[:200])


def test_pinned_source_fifo_no_blocking_batch4(tmp_path):
    import os as _os
    if not hasattr(_os, "mkfifo"):
        pytest.skip("mkfifo unavailable")
    for module, src in MODULES:
        bundle = clone(tmp_path, src, name=f"psfifo-{module.__name__}")
        (bundle / "PINNED_SOURCE.json").unlink()
        _os.mkfifo(bundle / "PINNED_SOURCE.json")
        result = module.run(bundle)  # completion proves no blocking read
        blob = json.dumps(result, default=str)
        assert "regular file" in blob or "non-regular" in blob, (module.__name__, blob[:200])


# ---------------------------------------------------------------------------
# ancestor-symlink scan non-entry + wrong-root regression
# ---------------------------------------------------------------------------


def test_contaminated_bundle_skips_lane_validation_batch4(tmp_path):
    """A symlinked lane artifact anywhere in the bundle means lanes are never
    read at all — fail-closed is no-read, not read-then-judge."""
    for module, src in MODULES:
        bundle = clone(tmp_path, src, name=f"cont-{module.__name__}")
        victim = tmp_path / f"victim-lane-{module.__name__}.json"
        victim.write_text('{"schema": "EVIL-LANE-MARKER"}')
        pin = load(bundle, "PINNED_SOURCE.json")
        target = bundle / pin["files"][-1]["path"]
        target.unlink()
        target.symlink_to(victim)
        result = module.run(bundle)
        blob = json.dumps(result, default=str)
        assert "EVIL-LANE-MARKER" not in blob, module.__name__
        assert "symlink" in blob, (module.__name__, blob[:200])
        lanes = result.get("lanes")
        if lanes is not None:
            assert lanes == {} or all(
                "never read" in json.dumps(l) or l.get("status") == "fail" for l in lanes.values()
            ), module.__name__


def test_wrong_root_lane_read_uses_caller_bundle_batch4(tmp_path):
    """Mutating the clone's first pinned file bytes (honestly re-pinned) must
    be visible when validating THAT bundle — validation reads the caller's
    bundle_root, never the module-global BUNDLE constant."""
    for module, src in MODULES:
        bundle = clone(tmp_path, src, name=f"wr-{module.__name__}")
        pin = load(bundle, "PINNED_SOURCE.json")
        entry = pin["files"][0]
        target = bundle / entry["path"]
        original = target.read_bytes()
        target.write_bytes(b"MUTATED-" + original)
        # do NOT re-pin: digest mismatch must surface from the clone's bytes
        result = module.run(bundle)
        blob = json.dumps(result, default=str)
        assert "digest mismatch" in blob or "not_established" in blob or result["status"] == "fail", \
            (module.__name__, blob[:300])


def test_nonvacuity_naive_read_follows_symlink_batch4(tmp_path):
    bundle = clone(tmp_path, RC_SRC)
    outside = tmp_path / "outside-pin-b4.json"
    outside.write_bytes(b'{"schema": "outside-controlled"}')
    (bundle / "PINNED_SOURCE.json").unlink()
    (bundle / "PINNED_SOURCE.json").symlink_to(outside)
    assert (bundle / "PINNED_SOURCE.json").read_bytes() == b'{"schema": "outside-controlled"}'
    assert ec.pin_read_problems(bundle, "PINNED_SOURCE.json")


# ---------------------------------------------------------------------------
# canonical helper scope pin + wiring
# ---------------------------------------------------------------------------


def test_non_regular_scan_evidence_components_scope_pinned(tmp_path):
    """The ancestor pre-check scope inherits evidence_components(): components
    at/below the last 'evidence' segment. A symlinked ancestor ABOVE that
    segment is deployer-controlled territory (out of scan scope), while a
    symlinked component at/below it blocks the walk."""
    import os as _os
    if not hasattr(_os, "mkfifo"):
        pytest.skip("mkfifo unavailable")
    # scope INSIDE: evidence/bundle with symlinked 'evidence' component -> no walk
    outside = tmp_path / "out"
    (outside / "bundle").mkdir(parents=True)
    _os.mkfifo(outside / "bundle" / "trap")
    evlink = tmp_path / "evidence"
    evlink.symlink_to(outside)
    assert ec.non_regular_contamination(evlink / "bundle") == []
    # control: real evidence-dir bundle with fifo is detected
    real = tmp_path / "real-evidence" / "bundle"
    real.mkdir(parents=True)
    _os.mkfifo(real / "trap")
    assert ec.non_regular_contamination(real), "in-scope fifo must be detected"


def test_batch4_canonical_wiring():
    for script in (
        "recheck_refinement_candidates.py",
        "recheck_replacement_measurement.py",
        "recheck_reqlinked_validation.py",
    ):
        source = (ROOT / "scripts" / script).read_text()
        assert "evidence_containment" in source, script
        assert "pin_read_problems" in source, script
        assert "strict_relpath" in source, script
        assert '"tmp", "var", "run", "home", "Users"' in source, script
    # spec_validation_boundary deliberately untouched in this batch
    spec_src = (ROOT / "scripts" / "spec_validation_boundary.py").read_text()
    assert "evidence_containment" not in spec_src or "pin_read_problems" not in spec_src




# ---------------------------------------------------------------------------
# round-2 c91a blocking fix: v1 input pin blocklist bypass
# ---------------------------------------------------------------------------


def _repin_file(bundle, rel_in_bundle):
    pin = load(bundle, "PINNED_SOURCE.json")
    data = (bundle / rel_in_bundle).read_bytes()
    for entry in pin["files"]:
        if entry["path"] == rel_in_bundle:
            entry["sha256"] = sha(data)
            if "bytes" in entry:
                entry["bytes"] = len(data)
            write_pin(bundle, pin)
            return True
    return False


def test_replacement_v1_input_pin_blocklist_bypass_closed(tmp_path):
    """c91a repro shape: a v1 candidates artifact whose inputs.validation.path
    is a lane-blocklisted but strict-valid confined path (tmp/...) must fail
    even after fully honest re-pinning — pin_read_problems alone is lexical
    and does not own the lane first-component policy."""
    bundle = clone(tmp_path, RM_SRC)
    ev = bundle / "artifacts" / "replacement_measurement"
    cands = sorted((ev / "candidates_v1").glob("*.json"))
    if not cands:
        pytest.skip("no candidates_v1 artifacts in vendored bundle")
    target_doc = cands[0]
    doc = json.loads(target_doc.read_text())
    inp = (doc.get("inputs") or {}).get("validation") or {}
    if not inp.get("path"):
        pytest.skip("candidate carries no inputs.validation pin")

    evil_rel = "tmp/GO03-evil-input.json"
    # non-vacuity precondition: the strict lexical layer ALONE accepts this path —
    # only the lane blocklist composition rejects it
    assert ec.strict_relpath(evil_rel) is not None
    assert not rm._is_stable_relative_path(evil_rel)

    evil_bytes = b'{"evil": "blocklist-bypass-attempt"}'
    evil_target = ev / evil_rel
    evil_target.parent.mkdir(parents=True, exist_ok=True)
    evil_target.write_bytes(evil_bytes)
    inp["path"] = evil_rel
    inp["sha256"] = sha(evil_bytes)
    target_doc.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n")

    # fully honest re-pin: candidate artifact bytes AND the planted evil file
    # are both correctly pinned, so the ONLY remaining signal is the
    # stable-path rejection — a pass here means the blocklist was bypassed
    cand_rel_in_bundle = str(target_doc.relative_to(bundle))
    assert _repin_file(bundle, cand_rel_in_bundle), "candidate artifact must be pinned"
    pin = load(bundle, "PINNED_SOURCE.json")
    evil_rel_in_bundle = str(evil_target.relative_to(bundle))
    pin["files"].append({"path": evil_rel_in_bundle, "sha256": sha(evil_bytes), "bytes": len(evil_bytes)})
    write_pin(bundle, pin)

    result = rm.run(bundle)
    blob = json.dumps(result, default=str)
    assert result["status"] == "fail", f"blocklist bypass must never pass: {blob[:300]}"
    assert "not a stable relative reference" in blob, blob[:400]


def test_wrong_root_lane_read_precision_batch4(tmp_path):
    """Lane-level wrong-root isolation: pin validation is bypassed entirely by
    honest re-pinning, so the ONLY failure source is a lane-level recomputation
    (pack cross-pin digest mismatch in refinement-candidates). If lane reads
    used the module-global bundle instead of the caller's clone, the mutation
    would be invisible and this test would pass vacuously."""
    bundle = clone(tmp_path, RC_SRC)
    pin = load(bundle, "PINNED_SOURCE.json")
    lane_artifact_rel = next(iter(rc.LANES.values()))
    artifact = bundle / lane_artifact_rel
    original = artifact.read_bytes()
    # mutate artifact bytes: same parseable shape is impossible to guarantee
    # generically, so corrupt one byte inside the JSON whitespace-tolerantly —
    # simplest robust mutation: append a trailing whitespace-only change that
    # alters bytes but not semantics? No — the cross-pin must break, so ANY
    # byte change works since digests are byte-exact.
    artifact.write_bytes(original + b"\n")
    # honest re-pin of the mutated artifact in PINNED_SOURCE: pin validation
    # now passes for this file; but the producer pack.json CONTENT still pins
    # the original digest, so the lane cross-pin recomputation must fail
    assert _repin_file(bundle, lane_artifact_rel)
    result = rc.run(bundle)
    blob = json.dumps(result, default=str)
    assert result["status"] == "fail", blob[:300]
    assert "cross-pin" in blob or "pack" in blob, blob[:400]
    # control: pin validation itself is clean — the failure is purely lane-level
    pin_problems = [p for p in result["top_level_problems"] if "digest mismatch" in p]
    assert not pin_problems, f"pin validation must be clean after honest repin: {pin_problems}"
