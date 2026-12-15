"""Consumer-side checks of a pinned Core erosion verdict."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "fixtures" / "erosion-recheck"
SCRIPT = ROOT / "scripts" / "recheck_erosion.py"
DEFAULT_MUMEI = ROOT.parent / "mumei" / "target" / "debug" / "mumei"


@pytest.fixture
def pack(tmp_path):
    return shutil.copytree(PACK, tmp_path / "pack")


@pytest.fixture
def mumei_bin():
    configured = os.environ.get("MUMEI_BIN")
    binary = Path(configured) if configured else DEFAULT_MUMEI
    if not binary.is_file() and not configured:
        pytest.skip("standalone checkout has no Core binary; build it or set MUMEI_BIN")
    assert binary.is_file(), "configured Core binary is missing"
    return binary


def run_recheck(pack, mumei_bin, *args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--pack-dir", str(pack), *args],
        env={**os.environ, "MUMEI_BIN": str(mumei_bin)},
        capture_output=True,
        text=True,
        check=False,
    )


def test_real_core_recomputes_the_pinned_erosion_verdict(mumei_bin):
    result = run_recheck(PACK, mumei_bin)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "erosion recheck verified: Core status=fail"


@pytest.mark.parametrize("name", ["baseline", "candidate"])
def test_tampered_input_fails_before_running_core(pack, name):
    source = pack / f"{name}.mm"
    source.write_bytes(source.read_bytes() + b"\n")
    result = run_recheck(pack, pack / "nonexistent-mumei")
    assert result.returncode == 1
    assert f"{name}_sha256 mismatch" in result.stderr
    assert result.stdout == ""


@pytest.mark.parametrize("field", ["status", "totals", "atoms"])
def test_tampered_producer_verdict_fails_closed(pack, mumei_bin, field):
    path = pack / "erosion-report.json"
    report = json.loads(path.read_bytes())
    if field == "status":
        report["status"] = "pass"
    elif field == "totals":
        report["totals"]["eroded"] = 0
    else:
        report["atoms"][0]["findings"][0]["reason_code"] = "unsupported_clause"
    path.write_text(json.dumps(report), encoding="utf-8")

    result = run_recheck(pack, mumei_bin)
    assert result.returncode == 1
    assert f"erosion verdict mismatch: {field}" in result.stderr
    assert result.stdout == ""


def test_missing_core_does_not_verify_the_report(pack):
    result = run_recheck(pack, pack / "nonexistent-mumei")
    assert result.returncode == 1
    assert "could not read evidence or execute Core" in result.stderr
    assert result.stdout == ""


def test_empty_report_fails_closed(pack):
    (pack / "erosion-report.json").write_bytes(b"")
    result = run_recheck(pack, pack / "nonexistent-mumei")
    assert result.returncode == 1
    assert "pinned report is not valid unambiguous JSON" in result.stderr
    assert result.stdout == ""


def test_unified_manifest_can_consume_the_recheck(mumei_bin):
    manifest = json.loads((ROOT / "scripts" / "recheck_manifest.json").read_bytes())
    lane = next(item for item in manifest["lanes"] if item["lane_id"] == "erosion-recheck")
    result = run_recheck(ROOT / lane["evidence_root"], mumei_bin, *lane["argv"])
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert lane["script"] == str(SCRIPT.relative_to(ROOT))
    assert report["schema"] == lane["recheck_report_schema"]
    assert report[lane["success"]["field"]] in lane["success"]["values"]
    assert report["core_status"] == "fail"
