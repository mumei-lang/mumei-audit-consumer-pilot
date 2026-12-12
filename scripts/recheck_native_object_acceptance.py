"""Independent consumer re-check of machine-TV native-object acceptance
evidence (consumer-pilot#108).

Consumer-owned lane: vendored native-object acceptance descriptor plus
pinned bundle/source inputs are re-validated without importing or executing
any producer validation script. What this lane establishes, honestly:

- digest/content identity of vendored bytes is INDEPENDENTLY recomputed
  consumer-side;
- verdict consistency replay runs through the pinned mumei binary — that is
  SAME-TOOLCHAIN finite observation, never independent semantic
  recomputation, and the report says so in machine-readable classes;
- producer-declared verdict independence remains visibly unresolved: a
  second implementation would be required, and none exists here;
- absent vendored inputs or absent pinned binary degrade to
  missing_evidence/not_established — never success;
- checks_not_performed negative space is validated as present and
  non-empty; its absence or truncation fails closed;
- no finite-check-to-unbounded-correspondence upgrade, no ABI/runtime/OS
  semantic claims, no correctness/approval/adequacy/equivalence claims.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evidence_containment as ec

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence" / "native-object-acceptance"
REPORT_SCHEMA = "mumei-audit-consumer-pilot.native-object-acceptance-recheck/v0"
PIN_SCHEMA = "mumei-audit-consumer-pilot.native-object-acceptance-pin/v0"
DESCRIPTOR_SCHEMA_PREFIX = "mumei.native-evidence-acceptance"
RECHECK_SCHEMA = "mumei.native-object-acceptance-recheck/v1"
HEX64 = re.compile(r"^[0-9a-f]{64}$")

SUPPORTED_NEVER = (
    "host_abi_semantics",
    "unbounded_correspondence",
    "semantic_equality",
    "correctness",
    "adoption",
    "approval",
    "semantic_equivalence",
)


def strict_loads(raw: bytes):
    def no_dupes(pairs):
        seen = {}
        for key, value in pairs:
            if key in seen:
                raise ValueError(f"duplicate key {key!r}")
            seen[key] = value
        return seen
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=no_dupes), None
    except (ValueError, UnicodeDecodeError) as exc:
        return None, str(exc)


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# Compile-time exact nested shape of this evidence tree (R4c). Two stages:
# top-level direct entries are exactly the top-level fileset plus `bundle/`;
# `bundle/` direct entries are exactly the nested fileset. Unknown direct
# entries are closed-set violations, never read; absent required files stay
# legacy missing_evidence semantics — missing names are never violations.
TOP_LEVEL_ENTRIES = frozenset({"PINNED_SOURCE.json", "acceptance.json", "source.mm", "bundle"})
BUNDLE_ENTRIES = frozenset({"native-bundle.json", "program", "program.ll", "program.o", "proof-cert.json"})


def _shape_scan(directory: Path, allowed: frozenset, label: str, problems: list[str]) -> None:
    """Name-listing-only closed-set scan — never reads a byte."""
    try:
        names = sorted(os.listdir(directory))
    except OSError:
        problems.append(f"{label}: unreadable — closed shape unverifiable")
        return
    for name in names:
        if name not in allowed:
            problems.append(f"{label}: closed-set violation — unknown entry {name!r} never read")


def nested_pack_gate_problems(evidence_root: Path) -> list[str]:
    """Whole-tree canonical gate + two-stage exact shape scan for the
    native-object-acceptance nested fixed tree. Non-empty return = hard stop:
    no byte under the root may be read. Absent root yields [] — ordinary
    absence is the legacy missing_evidence path, never contamination. The
    canonical gate covers symlink/non-regular entries across the whole tree
    (one evidence tree — recursive gating is not overbroad here) including
    evidence-scope ancestor components; this module adds only the two-stage
    closed-set shape scan. Lexical binding throughout: .resolve() never
    erases symlink identity. Local composition (R4c standalone): when a
    shared fixed-name helper lands in main this can migrate onto it."""
    problems: list[str] = []
    root = Path(evidence_root)
    if not os.path.lexists(root):
        return problems
    if ec.bundle_entry_gate(root, "native-object-acceptance evidence", problems):
        return problems
    if not root.is_dir():
        return problems  # non-dir root: legacy malformed/missing semantics
    _shape_scan(root, TOP_LEVEL_ENTRIES, "native-object-acceptance root", problems)
    bundle = root / "bundle"
    if bundle.is_dir():
        _shape_scan(bundle, BUNDLE_ENTRIES, "native-object-acceptance bundle", problems)
    return problems


def recheck(*, evidence_root: Path = EVIDENCE, mumei_bin: str | None = None, json_out: bool = False) -> dict:
    report: dict = {
        "schema": REPORT_SCHEMA,
        "lane": "native-object-acceptance",
        "never_supported": list(SUPPORTED_NEVER),
        "independence_classes": {
            "digest_content_identity": "independent_recomputation",
            "verdict_consistency_replay": "same_toolchain_finite_observation",
            "producer_verdict_independence": "producer_declared_unresolved — no second implementation exists",
        },
    }
    problems: list[str] = []
    report["problems"] = problems

    gate = nested_pack_gate_problems(evidence_root)
    if gate:
        problems.extend(gate)
        report["overall"] = "failed"
        return report

    pin_path = evidence_root / "PINNED_SOURCE.json"
    descriptor_path = evidence_root / "acceptance.json"
    source_path = evidence_root / "source.mm"
    bundle_dir = evidence_root / "bundle"
    for path, label in ((pin_path, "pin"), (descriptor_path, "descriptor"), (source_path, "source"), (bundle_dir / "native-bundle.json", "bundle record")):
        if not path.is_file():
            report["overall"] = "missing_evidence"
            report["reason"] = f"vendored {label} absent — absence of evidence, never success"
            return report

    pin_bytes = pin_path.read_bytes()
    pin, err = strict_loads(pin_bytes)
    if err or not isinstance(pin, dict) or pin.get("schema") != PIN_SCHEMA:
        problems.append(f"pin malformed or wrong schema: {err or 'schema mismatch'}")
        report["overall"] = "failed"
        return report

    descriptor_bytes = descriptor_path.read_bytes()
    descriptor, err = strict_loads(descriptor_bytes)
    if err or not isinstance(descriptor, dict):
        problems.append(f"descriptor malformed: {err or 'not an object'} — fail closed, no traceback surface")
        report["overall"] = "failed"
        return report

    # independent digest recomputation — content identity only
    digest_results = {}
    for key, path in (("descriptor_sha256", descriptor_path), ("source_sha256", source_path), ("bundle_record_sha256", bundle_dir / "native-bundle.json")):
        actual = _sha(path.read_bytes())
        declared = pin.get(key)
        digest_results[key] = {"declared": declared, "recomputed": actual, "match": declared == actual}
        if declared != actual:
            problems.append(f"{key} mismatch — vendored bytes diverge from the pin, fail closed")
    report["digest_content_identity"] = digest_results

    # descriptor shape + negative space validation
    if not str(descriptor.get("schema_version", "")).startswith(DESCRIPTOR_SCHEMA_PREFIX) and not str(descriptor.get("schema", "")).startswith(DESCRIPTOR_SCHEMA_PREFIX):
        problems.append(f"descriptor schema outside the expected family {DESCRIPTOR_SCHEMA_PREFIX!r}")
    checks_not_performed = descriptor.get("checks_not_performed")
    if not isinstance(checks_not_performed, list) or not checks_not_performed:
        problems.append("checks_not_performed missing, truncated, or empty — absent negative space is never a complete check list, fail closed")
    else:
        report["checks_not_performed_count"] = len(checks_not_performed)
    if descriptor.get("accepted") is not True:
        problems.append("vendored descriptor does not record acceptance — lane validates acceptance evidence, not rejections")
    build_id = descriptor.get("build_id")
    if not isinstance(build_id, str) or not HEX64.fullmatch(build_id):
        problems.append("descriptor build_id missing or malformed")

    if problems:
        report["overall"] = "failed"
        return report

    # harness invocation through the pinned binary boundary — honest
    # not_established when the harness is absent or digest-mismatched
    binary = mumei_bin or os.environ.get("MUMEI_BIN") or "/home/ubuntu/repos/mumei/target/debug/mumei"
    try:
        bin_present = Path(binary).is_file()
    except PermissionError:
        bin_present = False
    if not bin_present:
        report["overall"] = "not_established"
        report["reason"] = "pinned mumei binary absent — harness replay cannot run; digest identity established, verdict consistency not established"
        report["digest_identity_established"] = True
        return report
    actual_bin_sha = _sha(Path(binary).read_bytes())
    declared_bin_sha = pin.get("mumei_binary_sha256")
    report["binary_binding"] = {"declared": declared_bin_sha, "recomputed": actual_bin_sha, "match": declared_bin_sha == actual_bin_sha}
    if declared_bin_sha != actual_bin_sha:
        report["overall"] = "not_established"
        report["reason"] = "pinned binary digest mismatch — the harness boundary is not the pinned toolchain; replay would be a different-toolchain observation, honestly not established"
        return report

    try:
        proc = subprocess.run(
            [binary, "native-bundle", "recheck-object-acceptance",
             str(bundle_dir), str(source_path), str(descriptor_path),
             "--expected-build-id", build_id, "--json"],
            capture_output=True, timeout=300, cwd=evidence_root, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        report["overall"] = "not_established"
        report["reason"] = f"harness invocation failed: {type(exc).__name__}"
        return report
    if proc.returncode != 0:
        report["overall"] = "failed"
        problems.append("harness replay rejected the vendored evidence — verdict inconsistency or tampering, fail closed")
        return report
    replay, err = strict_loads(proc.stdout)
    if err or not isinstance(replay, dict):
        problems.append(f"harness output unparseable: {err or 'not an object'}")
        report["overall"] = "failed"
        return report
    if replay.get("schema_version") != RECHECK_SCHEMA:
        problems.append(f"harness report schema {replay.get('schema_version')!r} is not {RECHECK_SCHEMA}")
    if replay.get("recheck") != "evaluated" or replay.get("consistent") is not True:
        problems.append("harness replay inconsistent or unevaluated — verdict flip or tampered evidence, fail closed")
    replay_cnp = replay.get("checks_not_performed")
    if not isinstance(replay_cnp, list) or not replay_cnp:
        problems.append("harness replay negative space missing — truncated checks_not_performed fails closed")
    # stale build-id / fingerprint binding: replay pins must match the descriptor identity
    if isinstance(replay.get("expected_build_id"), str) and replay["expected_build_id"] != build_id:
        problems.append("replay build-id binding diverges from the descriptor — stale or mismatched evidence fingerprint binding")
    report["replay"] = {
        "schema_version": replay.get("schema_version"),
        "consistent": replay.get("consistent"),
        "checks_performed": replay.get("checks_performed"),
        "checks_not_performed_count": len(replay_cnp) if isinstance(replay_cnp, list) else 0,
        "classification": "same_toolchain_finite_observation — replay through the pinned binary is never independent semantic recomputation",
    }
    if problems:
        report["overall"] = "failed"
        return report
    report["overall"] = "verified"
    report["verification_ceiling"] = (
        "digest/content identity independently recomputed; verdict consistency is same-toolchain finite "
        "observation through the pinned binary; producer verdict independence remains unresolved "
        "(producer_declared) — never host ABI semantics, unbounded correspondence, semantic equality, "
        "correctness, adoption, approval, or semantic equivalence"
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--mumei-bin", default=None)
    args = parser.parse_args()
    report = recheck(mumei_bin=args.mumei_bin)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["overall"] == "verified" else 1


if __name__ == "__main__":
    sys.exit(main())
