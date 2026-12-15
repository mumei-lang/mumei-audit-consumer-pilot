"""Consumer recheck of recorded certificate toolchain values, not authenticity."""

from __future__ import annotations

import argparse
import json
import os
import stat
import subprocess
from pathlib import Path

if __package__:
    from . import evidence_containment as ec
else:
    import evidence_containment as ec


PIN_LIMIT = 64 * 1024
INPUT_LIMIT = 32 * 1024 * 1024
REPORT_LIMIT = 1024 * 1024
FIELDS = (
    "mumei_version",
    "z3_version",
    "verifier_policy_version",
    "core_git_commit",
    "core_build_profile",
    "core_target_triple",
    "std_tree_digest",
)
BOUNDARY = "Recorded-vs-expected consistency only; publisher authenticity not checked."


def strict_json(data):
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result

    def non_json_constant(_):
        raise ValueError("non-JSON constant")

    return json.loads(data, object_pairs_hook=unique_object, parse_constant=non_json_constant)


def contained_file(root, rel, limit):
    if ec.pin_read_problems(root, rel):
        raise ValueError("unsafe input")
    path = root / rel
    metadata = path.lstat()
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > limit:
        raise ValueError("unsupported input type or size")
    return path


def review_root(path):
    absolute = Path(path).absolute()
    root = Path(absolute.anchor)
    for part in absolute.parts[1:]:
        if part == "..":
            root = root.parent
        else:
            root /= part
            if not stat.S_ISDIR(root.lstat().st_mode):
                raise ValueError("invalid root")
    return root


def field_value(field, value):
    if field == "verifier_policy_version":
        return type(value) is int and 0 <= value <= 0xFFFFFFFF
    return isinstance(value, str) and bool(value)


def toolchain_report(raw, pinned, returncode):
    if len(raw) > REPORT_LIMIT:
        raise ValueError("oversized Core report")
    result = strict_json(raw)
    if not isinstance(result, dict):
        raise ValueError("invalid Core report")
    observed = result.get("observed_toolchain")
    verification = result.get("pin_verification")
    if not isinstance(verification, dict):
        raise ValueError("missing Core pin result")
    status = verification.get("status")
    rows = verification.get("mismatches")
    error = verification.get("error")
    if not isinstance(rows, list) or len(rows) > len(FIELDS):
        raise ValueError("invalid Core mismatch list")
    if observed is None and status == "unchecked" and not rows and returncode != 0:
        return None, "unchecked", [], "Core could not load the certificate"
    if not isinstance(observed, dict) or set(observed) != set(FIELDS):
        raise ValueError("invalid Core toolchain observations")
    for field, value in observed.items():
        if value is not None and (
            not field_value(field, value) or (field == "verifier_policy_version" and value == 0)
        ):
            raise ValueError("invalid observed toolchain value")

    if status == "invalid" and pinned and not rows and returncode != 0:
        return observed, "unchecked", [], "Core rejected the toolchain pin"
    if status == "mismatch" and pinned and rows and error is None:
        mismatches = []
        seen = set()
        for row in rows:
            if not isinstance(row, dict) or set(row) != {"field", "expected", "observed"}:
                raise ValueError("invalid Core mismatch")
            field = row["field"]
            if not isinstance(field, str) or field not in FIELDS or field in seen:
                raise ValueError("invalid Core mismatch field")
            expected, actual = row["expected"], row["observed"]
            if (
                not field_value(field, expected)
                or (actual is not None and not field_value(field, actual))
                or actual != observed[field]
                or expected == actual
            ):
                raise ValueError("inconsistent Core mismatch")
            seen.add(field)
            mismatches.append(row)
        return observed, "mismatched", mismatches, "toolchain pin did not match"
    if status == ("matched" if pinned else "unchecked") and not rows and error is None:
        return observed, status, [], "Core verification failed" if returncode != 0 else None
    raise ValueError("unexpected Core pin result")


def recheck(root, certificate, source=None, pin=None, mumei_bin=None):
    report = {
        "accepted": False,
        "boundary": BOUNDARY,
        "observed_toolchain": None,
        "pin_verification": {"status": "unchecked", "mismatches": []},
        "core_exit_code": None,
        "error": None,
    }
    try:
        root = review_root(root)
        cert_path = contained_file(root, certificate, INPUT_LIMIT)
        if source is None:
            with cert_path.open("rb") as stream:
                data = stream.read(INPUT_LIMIT + 1)
            if len(data) > INPUT_LIMIT:
                raise ValueError("oversized certificate")
            document = strict_json(data)
            source = document.get("file") if isinstance(document, dict) else None
        source_path = contained_file(root, source, INPUT_LIMIT)
        pin_path = contained_file(root, pin, PIN_LIMIT) if pin is not None else None
    except (OSError, ValueError, RecursionError, RuntimeError):
        report["error"] = "invalid or unavailable contained certificate, source, or pin input"
        return report

    binary = mumei_bin or os.environ.get("MUMEI_BIN")
    if not binary or not Path(binary).is_absolute():
        report["error"] = "an absolute path to a trusted Core executable is required"
        return report
    command = [binary, "verify-cert", str(cert_path), str(source_path), "--strict", "--json"]
    if pin_path is not None:
        command.extend(["--toolchain-pin", str(pin_path)])
    try:
        child = subprocess.run(
            command,
            cwd=root,
            env={
                name: os.environ[name]
                for name in ("PATH", "HOME", "LD_LIBRARY_PATH", "SYSTEMROOT", "MUMEI_STD_PATH")
                if name in os.environ
            },
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=60,
            check=False,
        )
    except (OSError, ValueError, subprocess.TimeoutExpired):
        report["error"] = "Core verification did not complete"
        return report
    report["core_exit_code"] = child.returncode
    try:
        observed, status, mismatches, error = toolchain_report(
            child.stdout, pinned=pin_path is not None, returncode=child.returncode
        )
    except (ValueError, RecursionError):
        report["error"] = "invalid or inconsistent Core toolchain report"
        return report
    report["observed_toolchain"] = observed
    report["pin_verification"] = {"status": status, "mismatches": mismatches}
    report["error"] = error
    report["accepted"] = error is None and child.returncode == 0
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("certificate", help="certificate path relative to the review root")
    parser.add_argument("source", nargs="?", help="source path relative to the review root")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--toolchain-pin", help="expected pin path relative to the review root")
    parser.add_argument("--mumei-bin", help="absolute path to trusted Core (defaults to MUMEI_BIN)")
    args = parser.parse_args()
    report = recheck(args.root, args.certificate, args.source, args.toolchain_pin, args.mumei_bin)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["accepted"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
