"""Containment-migration regression tests for the _is_stable_relative_path family batch.

Covers recheck_migration_readiness, recheck_multi_round_measurement and
recheck_payment_readiness after migration onto canonical strict_relpath plus
pin_read_problems read closure, with the lane-specific first-component
blocklist preserved as a separate condition (parent policy decision).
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
import recheck_migration_readiness as mr  # noqa: E402
import recheck_multi_round_measurement as mrm  # noqa: E402
import recheck_payment_readiness as pr  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MR_SRC = ROOT / "evidence" / "migration-readiness"
MRM_SRC = ROOT / "evidence" / "multi-round-measurement"
PR_SRC = ROOT / "evidence" / "payment-readiness"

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


def test_migration_readiness_valid_bundle_unchanged(tmp_path):
    report = mr.run(clone(tmp_path, MR_SRC))
    assert not report["top_level_problems"], report["top_level_problems"]


def test_multi_round_valid_bundle_unchanged(tmp_path):
    report = mrm.run_recheck(clone(tmp_path, MRM_SRC))
    assert report["overall"] != "not_established" or not report.get("problems"), json.dumps(report)[:300]


def test_payment_readiness_valid_bundle_unchanged(tmp_path):
    report = pr.run(clone(tmp_path, PR_SRC))
    assert not report["top_level_problems"], report["top_level_problems"]


# ---------------------------------------------------------------------------
# lane-specific blocklist: defense-in-depth responsibility split
# ---------------------------------------------------------------------------


def test_blocklist_first_components_still_rejected_all_three():
    """The lane blocklist is preserved even though these paths are lexically
    valid strict relpaths — strict passes them, the lane condition rejects."""
    for blocked in ("tmp/evidence/x.json", "var/lib/x.json", "run/x.json", "home/user/x.json", "Users/x.json"):
        assert ec.strict_relpath(blocked) is not None, f"strict must accept {blocked!r} (lexically valid)"
        for module in (mr, mrm, pr):
            assert module._is_stable_relative_path(blocked) is False, (module.__name__, blocked)


def test_strict_carriers_rejected_before_blocklist_all_three():
    """Responsibility split fixed in tests: strict_relpath owns the lexical
    carriers, the lane blocklist owns the first-component policy."""
    for carrier in TRAVERSAL_CARRIERS:
        assert ec.strict_relpath(carrier) is None
        for module in (mr, mrm, pr):
            assert module._is_stable_relative_path(carrier) is False
    # a clean non-blocked path passes both layers
    for module in (mr, mrm, pr):
        assert module._is_stable_relative_path("scenarios/lane/report.json") is True


def test_old_inline_accepted_strict_rejects_batch3():
    """Non-vacuity: the pre-migration inline shape accepted these carriers."""
    def old_inline(value):
        if not isinstance(value, str) or not value:
            return False
        if value.startswith("/") or "\\" in value or (len(value) > 1 and value[1] == ":"):
            return False
        if ".." in value.split("/"):
            return False
        return value.split("/")[0] not in {"tmp", "var", "run", "home", "Users"}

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


@pytest.mark.parametrize("evil", TRAVERSAL_CARRIERS)
def test_migration_readiness_pin_carriers_fail_closed(tmp_path, evil):
    bundle = clone(tmp_path, MR_SRC)
    _mutate_first_pin_path(bundle, evil)
    report = mr.run(bundle)
    assert report["top_level_problems"], f"carrier {evil!r} must fail closed"
    assert report["status"] == "fail"


@pytest.mark.parametrize("evil", TRAVERSAL_CARRIERS)
def test_multi_round_pin_carriers_fail_closed(tmp_path, evil):
    bundle = clone(tmp_path, MRM_SRC)
    _mutate_first_pin_path(bundle, evil)
    report = mrm.run_recheck(bundle)
    blob = json.dumps(report, default=str)
    assert "not_established" in blob or "unsafe" in blob or "strict" in blob, blob[:200]


@pytest.mark.parametrize("evil", TRAVERSAL_CARRIERS)
def test_payment_readiness_pin_carriers_fail_closed(tmp_path, evil):
    bundle = clone(tmp_path, PR_SRC)
    _mutate_first_pin_path(bundle, evil)
    report = pr.run(bundle)
    assert report["top_level_problems"], f"carrier {evil!r} must fail closed"


# ---------------------------------------------------------------------------
# symlinked pin target with byte-identical victim content never passes
# ---------------------------------------------------------------------------


def _symlink_repro(bundle):
    victim = bundle.parent / "victim-outside.bin"
    pin = load(bundle, "PINNED_SOURCE.json")
    entry = pin["files"][0]
    target = bundle / entry["path"]
    victim.write_bytes(target.read_bytes())
    entry["sha256"] = sha(victim.read_bytes())
    target.unlink()
    target.symlink_to(victim)
    write_pin(bundle, pin)


def test_migration_readiness_symlinked_pin_never_passes(tmp_path):
    bundle = clone(tmp_path, MR_SRC)
    _symlink_repro(bundle)
    report = mr.run(bundle)
    assert report["status"] == "fail"
    assert report["top_level_problems"]


def test_multi_round_symlinked_pin_never_passes(tmp_path):
    bundle = clone(tmp_path, MRM_SRC)
    _symlink_repro(bundle)
    report = mrm.run_recheck(bundle)
    assert report["overall"] == "not_established"
    assert "symlink" in json.dumps(report)


def test_payment_readiness_symlinked_pin_never_passes(tmp_path):
    bundle = clone(tmp_path, PR_SRC)
    _symlink_repro(bundle)
    report = pr.run(bundle)
    assert report["status"] == "fail"
    assert report["top_level_problems"]


# ---------------------------------------------------------------------------
# non-regular pin targets structured, never crashing/blocking
# ---------------------------------------------------------------------------


def _replace_first_pin_with(bundle, maker):
    pin = load(bundle, "PINNED_SOURCE.json")
    target = bundle / pin["files"][0]["path"]
    target.unlink()
    maker(target)
    write_pin(bundle, pin)


def test_migration_readiness_directory_pin_no_crash(tmp_path):
    bundle = clone(tmp_path, MR_SRC)
    _replace_first_pin_with(bundle, lambda t: t.mkdir())
    report = mr.run(bundle)
    assert report["status"] == "fail"


def test_multi_round_directory_pin_no_crash(tmp_path):
    bundle = clone(tmp_path, MRM_SRC)
    _replace_first_pin_with(bundle, lambda t: t.mkdir())
    report = mrm.run_recheck(bundle)
    assert report["overall"] == "not_established"


def test_payment_readiness_directory_pin_no_crash(tmp_path):
    bundle = clone(tmp_path, PR_SRC)
    _replace_first_pin_with(bundle, lambda t: t.mkdir())
    report = pr.run(bundle)
    assert report["status"] == "fail"


def test_fifo_pin_never_blocks_all_three(tmp_path):
    import os as _os
    if not hasattr(_os, "mkfifo"):
        pytest.skip("mkfifo unavailable")
    for module, src, fn in ((mr, MR_SRC, "run"), (mrm, MRM_SRC, "run_recheck"), (pr, PR_SRC, "run")):
        bundle = clone(tmp_path, src, name=f"fifo-{module.__name__}")
        _replace_first_pin_with(bundle, lambda t: _os.mkfifo(t))
        result = getattr(module, fn)(bundle)  # completing at all proves no blocking read
        blob = json.dumps(result, default=str)
        assert "regular file" in blob or "symlink" in blob or "contamination" in blob, (module.__name__, blob[:200])


# ---------------------------------------------------------------------------
# PINNED_SOURCE itself: never read when contaminated or non-regular
# ---------------------------------------------------------------------------


def test_pinned_source_symlink_outside_never_read_all_three(tmp_path):
    for module, src, fn in ((mr, MR_SRC, "run"), (mrm, MRM_SRC, "run_recheck"), (pr, PR_SRC, "run")):
        bundle = clone(tmp_path, src, name=f"ps-{module.__name__}")
        outside = tmp_path / f"outside-ps-{module.__name__}.json"
        evil = json.loads((bundle / "PINNED_SOURCE.json").read_text())
        evil["schema"] = "EVIL-OUTSIDE-SCHEMA-MARKER"
        outside.write_text(json.dumps(evil))
        (bundle / "PINNED_SOURCE.json").unlink()
        (bundle / "PINNED_SOURCE.json").symlink_to(outside)
        result = getattr(module, fn)(bundle)
        blob = json.dumps(result, default=str)
        assert "EVIL-OUTSIDE-SCHEMA-MARKER" not in blob, module.__name__
        assert "symlink" in blob or "contamination" in blob, (module.__name__, blob[:200])


def test_pinned_source_fifo_no_blocking_all_three(tmp_path):
    import os as _os
    if not hasattr(_os, "mkfifo"):
        pytest.skip("mkfifo unavailable")
    for module, src, fn in ((mr, MR_SRC, "run"), (mrm, MRM_SRC, "run_recheck"), (pr, PR_SRC, "run")):
        bundle = clone(tmp_path, src, name=f"psfifo-{module.__name__}")
        (bundle / "PINNED_SOURCE.json").unlink()
        _os.mkfifo(bundle / "PINNED_SOURCE.json")
        result = getattr(module, fn)(bundle)  # completion proves no blocking read
        blob = json.dumps(result, default=str)
        assert "regular file" in blob or "non-regular" in blob, (module.__name__, blob[:200])


def test_nonvacuity_naive_read_follows_symlink_batch3(tmp_path):
    bundle = clone(tmp_path, MR_SRC)
    outside = tmp_path / "outside-pin.json"
    outside.write_bytes(b'{"schema": "outside-controlled"}')
    (bundle / "PINNED_SOURCE.json").unlink()
    (bundle / "PINNED_SOURCE.json").symlink_to(outside)
    assert (bundle / "PINNED_SOURCE.json").read_bytes() == b'{"schema": "outside-controlled"}'
    assert ec.pin_read_problems(bundle, "PINNED_SOURCE.json")


def test_nonvacuity_fifo_open_blocks_without_data(tmp_path):
    """Direct structural evidence that a FIFO read carries no pin bytes and
    any read-before-validate design hangs: O_RDONLY|O_NONBLOCK on an unwritten
    FIFO yields EOF-immediately/no data, and a blocking open would wait for a
    writer that never comes."""
    import os as _os
    if not hasattr(_os, "mkfifo"):
        pytest.skip("mkfifo unavailable")
    fifo = tmp_path / "pin-fifo"
    _os.mkfifo(fifo)
    fd = _os.open(fifo, _os.O_RDONLY | _os.O_NONBLOCK)
    try:
        assert _os.read(fd, 16) == b""
    finally:
        _os.close(fd)


# ---------------------------------------------------------------------------
# canonical wiring
# ---------------------------------------------------------------------------


def test_batch3_canonical_wiring():
    for script in (
        "recheck_migration_readiness.py",
        "recheck_multi_round_measurement.py",
        "recheck_payment_readiness.py",
    ):
        source = (ROOT / "scripts" / script).read_text()
        assert "evidence_containment" in source, script
        assert "pin_read_problems" in source, script
        assert "strict_relpath" in source, script
        assert '".." in value.split' not in source, script
        # blocklist preserved verbatim
        assert '"tmp", "var", "run", "home", "Users"' in source, script
