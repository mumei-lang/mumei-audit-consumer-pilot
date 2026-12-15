"""Check pinned input bytes and replay the erosion verdict with local Core."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from evidence_containment import fixed_pack_shape_gate

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PACK = ROOT / "fixtures" / "erosion-recheck"
DEFAULT_MUMEI = ROOT.parent / "mumei" / "target" / "debug" / "mumei"
REPORT_NAME = "erosion-report.json"
INPUT_NAMES = ("baseline.mm", "candidate.mm")
SCHEMA = "mumei.erosion-report/v1"
RECHECK_SCHEMA = "mumei-audit-consumer-pilot.erosion-recheck/v0"
EXIT_CODES = {"pass": 0, "fail": 1}


class RecheckError(ValueError):
    pass


def _unique_members(pairs: list[tuple[str, object]]) -> dict:
    members = dict(pairs)
    if len(members) != len(pairs):
        raise ValueError("duplicate JSON member")
    return members


def _read_report(raw: bytes, label: str) -> dict:
    try:
        report = json.loads(raw, object_pairs_hook=_unique_members)
    except (ValueError, RecursionError):
        raise RecheckError(f"{label} is not valid unambiguous JSON") from None
    if (
        not isinstance(report, dict)
        or report.get("schema") != SCHEMA
        or report.get("status") not in ("pass", "fail")
        or not isinstance(report.get("totals"), dict)
        or not isinstance(report.get("atoms"), list)
    ):
        raise RecheckError(f"{label} has an invalid erosion report shape")
    return report


def recheck(pack_dir: Path, mumei_bin: str | Path | None = None) -> str:
    if fixed_pack_shape_gate(pack_dir, (*INPUT_NAMES, REPORT_NAME)):
        raise RecheckError("invalid erosion evidence pack layout")
    pinned = _read_report((pack_dir / REPORT_NAME).read_bytes(), "pinned report")
    inputs = {name: (pack_dir / name).read_bytes() for name in INPUT_NAMES}
    digests = {
        f"{Path(name).stem}_sha256": hashlib.sha256(raw).hexdigest()
        for name, raw in inputs.items()
    }
    for field, actual in digests.items():
        if pinned.get(field) != actual:
            raise RecheckError(f"{field} mismatch: pinned report does not bind the input bytes")

    binary = Path(mumei_bin or os.environ.get("MUMEI_BIN") or DEFAULT_MUMEI).resolve()
    with TemporaryDirectory(prefix="erosion-recheck-") as directory:
        for name, raw in inputs.items():
            (Path(directory) / name).write_bytes(raw)
        completed = subprocess.run(
            [str(binary), "erosion", "candidate.mm", "--baseline", "baseline.mm", "--json"],
            cwd=directory,
            capture_output=True,
            check=False,
            timeout=60,
        )
    if completed.returncode not in EXIT_CODES.values():
        raise RecheckError(f"Core erosion replay failed with exit {completed.returncode}")
    replay = _read_report(completed.stdout, "recomputed report")
    if completed.returncode != EXIT_CODES[replay["status"]]:
        raise RecheckError("Core erosion exit code disagrees with recomputed status")
    for field, actual in digests.items():
        if replay.get(field) != actual:
            raise RecheckError(f"{field} mismatch: Core did not report the checked input bytes")

    for field in ("status", "totals", "atoms"):
        if json.dumps(replay[field], sort_keys=True) != json.dumps(pinned[field], sort_keys=True):
            raise RecheckError(f"erosion verdict mismatch: {field}")
    return replay["status"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack-dir", type=Path, default=DEFAULT_PACK)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    status = None
    problems = []
    try:
        status = recheck(args.pack_dir)
    except RecheckError as error:
        problems.append(str(error))
    except subprocess.TimeoutExpired:
        problems.append("Core replay timed out")
    except OSError:
        problems.append("could not read evidence or execute Core")
    if args.json:
        print(json.dumps({
            "schema": RECHECK_SCHEMA,
            "overall": "failed" if problems else "verified",
            "core_status": status,
            "problems": problems,
        }))
    elif problems:
        print(f"erosion recheck failed: {problems[0]}", file=sys.stderr)
    else:
        print(f"erosion recheck verified: Core status={status}")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
