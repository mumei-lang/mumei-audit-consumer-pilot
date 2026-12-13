#!/usr/bin/env python3
"""Unified one-command consumer evidence re-checking (consumer-pilot#85).

Runs every independent re-check lane registered in ``scripts/recheck_manifest.json``
as a subprocess, deterministically, without network or producer credentials, and
emits one machine-readable report. Design rules:

- lanes are never collapsed into a single approval/correctness/adequacy score —
  the report keeps per-lane outcomes and disjoint category counts with visible
  denominators;
- a failing lane stays visible; absence of a lane or its evidence never counts
  as success; ``not_established`` is never zero;
- lane registration is fail-closed: a ``scripts/recheck_*.py`` file missing from
  the manifest (stale registration), a manifest entry pointing at a missing
  script, duplicate lane ids, duplicate scripts, pin schema drift, or report
  schema mismatch are all problems that fail the run;
- per-lane outcome vocabulary is exactly ``verified`` / ``failed`` /
  ``not_established`` / ``missing_evidence``:
    * ``missing_evidence`` — evidence root or pin file absent before the lane ran;
    * ``verified`` — exit 0, parseable report of the pinned schema, and the
      manifest success extraction matches;
    * ``failed`` — nonzero exit with a parseable report of the pinned schema
      (the lane itself rendered a negative verdict on the evidence);
    * ``not_established`` — anything else: exit 0 without a success match,
      crashed lane, unparseable output, or report/pin schema drift. The lane
      verdict was never established, which is honestly different from failure
      and equally fails the aggregate.

The aggregate is ``verified`` only when every required lane is verified and
there are no registration problems. This establishes internal consistency of
the vendored evidence under independent consumer re-checking — never approval,
correctness, adequacy, business suitability, or semantic equivalence of the
produced artifacts.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import evidence_containment as ec

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "scripts" / "recheck_manifest.json"

MANIFEST_SCHEMA = "mumei-audit-consumer-pilot.recheck-manifest/v0"
REPORT_SCHEMA = "mumei-audit-consumer-pilot.unified-recheck/v0"
LANE_TIMEOUT_SECONDS = 600

OUTCOME_VOCABULARY = ("verified", "failed", "not_established", "missing_evidence")


def load_manifest(manifest_path: Path, problems: list) -> dict | None:
    if not manifest_path.exists():
        problems.append("recheck manifest missing — lane registration cannot be verified")
        return None
    try:
        manifest = json.loads(manifest_path.read_text())
    except json.JSONDecodeError as exc:
        problems.append(f"recheck manifest malformed JSON — registration fail-closed: {exc}")
        return None
    if not isinstance(manifest, dict) or manifest.get("schema") != MANIFEST_SCHEMA:
        problems.append(f"manifest schema must be exactly {MANIFEST_SCHEMA} — stale or migrated schema rejected")
        return None
    if not isinstance(manifest.get("lanes"), list) or not manifest["lanes"]:
        problems.append("manifest has no lanes list")
        return None
    return manifest


def check_registration(manifest: dict, repo_root: Path, problems: list) -> list:
    """Fail-closed lane registration: stale, missing, and duplicate entries."""
    lanes = [lane for lane in manifest["lanes"] if isinstance(lane, dict)]
    malformed = len(manifest["lanes"]) - len(lanes)
    if malformed:
        problems.append(f"{malformed} manifest lane entry is not an object — malformed registration is never lane evidence")
    ids = [lane.get("lane_id") for lane in lanes]
    for lid in ids:
        if ids.count(lid) != 1:
            problems.append(f"duplicate lane registration: {lid}")
    scripts = [lane.get("script") for lane in lanes]
    for script in scripts:
        if scripts.count(script) != 1:
            problems.append(f"script registered for multiple lanes: {script}")
    registered = set(scripts)
    scripts_dir = repo_root / "scripts"
    on_disk = {str(p.relative_to(repo_root)) for p in sorted(scripts_dir.glob("recheck_*.py"))}
    for rel in sorted(on_disk - registered):
        problems.append(
            f"unregistered lane script: {rel} — adding a recheck lane without manifest registration is stale registration and fails closed"
        )
    for rel in sorted(registered - on_disk):
        problems.append(f"manifest entry points at missing script: {rel}")
    return lanes


def validate_success_shape(success: object) -> list[str]:
    """Fail-closed shape validation of the manifest success extraction (#87).

    ``success`` is trusted registration metadata, but a malformed shape must
    produce machine-readable registration problems — never an AttributeError
    traceback mid-run and never silently-executed lanes."""
    problems: list[str] = []
    if not isinstance(success, dict):
        return [f"success must be an object, got {type(success).__name__}"]
    field = success.get("field")
    if not isinstance(field, str) or not field:
        problems.append("success.field must be a non-empty string")
    values = success.get("values")
    if not isinstance(values, list) or not values:
        problems.append("success.values must be a non-empty list")
    return problems


def extract_json(stdout: str) -> dict | None:
    try:
        data = json.loads(stdout)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def run_lane(lane: dict, repo_root: Path) -> dict:
    lid = lane["lane_id"]
    result = {"lane_id": lid, "required": bool(lane.get("required")), "outcome": "not_established", "executed": False, "problems": []}
    problems = result["problems"]

    evidence_root = repo_root / lane["evidence_root"]
    pin_file = repo_root / lane["pin_file"]
    problems.extend(ec.pin_read_problems(repo_root, lane["pin_file"]))
    if problems:
        return result
    if not evidence_root.is_dir():
        result["outcome"] = "missing_evidence"
        problems.append(f"evidence root missing: {lane['evidence_root']} — absence of evidence is never success")
        return result
    if not pin_file.exists():
        result["outcome"] = "missing_evidence"
        problems.append(f"pin file missing: {lane['pin_file']} — provenance boundary absent, evidence cannot be trusted")
        return result
    try:
        pin = json.loads(pin_file.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as exc:
        result["outcome"] = "not_established"
        problems.append(f"pin file malformed JSON: {exc}")
        return result
    if not isinstance(pin, dict):
        result["outcome"] = "not_established"
        problems.append("pin file is valid JSON but not an object — a malformed trusted boundary must never fail open")
        return result
    if pin.get("schema") != lane.get("pin_schema"):
        result["outcome"] = "not_established"
        problems.append(
            f"pin schema mismatch: vendored pin is {pin.get('schema')!r}, manifest expects {lane.get('pin_schema')!r} — stale or migrated producer pin rejected"
        )
        return result

    result["executed"] = True
    cmd = [sys.executable, str(repo_root / lane["script"])] + list(lane.get("argv", []))
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, cwd=repo_root, timeout=LANE_TIMEOUT_SECONDS, check=False)
    except subprocess.TimeoutExpired:
        problems.append(f"lane timed out after {LANE_TIMEOUT_SECONDS}s — verdict never established")
        return result

    report = extract_json(proc.stdout)
    if report is None:
        detail = "crashed without a machine-readable report" if proc.returncode != 0 else "exit 0 but no parseable machine-readable report"
        problems.append(f"lane {detail} — a lane that does not report cannot establish anything (stderr tail: {(proc.stderr or '').strip()[-200:]!r})")
        return result

    if report.get("schema") != lane.get("recheck_report_schema"):
        problems.append(
            f"report schema mismatch: lane emitted {report.get('schema')!r}, manifest expects {lane.get('recheck_report_schema')!r} — schema/version drift rejected"
        )
        return result

    # additive passthrough (consumer-pilot#104): when the lane emits an
    # edge-level semantic export, carry it into the unified entry so the
    # semantic trust rollup can consume it without re-running lanes. the
    # passthrough never alters outcome verification — outcomes stay exactly
    # as established above
    semantic = report.get("semantic")
    if isinstance(semantic, dict):
        result["semantic"] = semantic
    # aggregate lanes (migration-trust-report) carry per-row reports instead
    per_row = {}
    for row_key, row in (report.get("lanes") or {}).items() if isinstance(report.get("lanes"), dict) else []:
        if isinstance(row, dict) and isinstance(row.get("semantic"), dict):
            per_row[row_key] = row["semantic"]
    if per_row:
        # additive passthrough only — the semantic rollup consumes the lane-level
        # merged export, never these row entries; they are not a coverage input
        result["row_semantics"] = per_row

    success = lane.get("success", {})
    value = report.get(success.get("field"))
    matched = value in success.get("values", [])

    if proc.returncode == 0 and matched:
        result["outcome"] = "verified"
    elif proc.returncode == 0:
        result["outcome"] = "not_established"
        problems.append(
            f"lane exited 0 but success extraction did not match ({success.get('field')}={value!r}) — exit-code success must never launder a non-positive report"
        )
    elif matched:
        # contradictory surface: nonzero exit yet success-shaped report — trust nothing
        result["outcome"] = "not_established"
        problems.append("lane exited nonzero yet emitted a success-shaped report — contradictory surface, verdict not established")
    else:
        result["outcome"] = "failed"
        lane_problems = report.get("problems") or report.get("checks") or []
        if isinstance(lane_problems, list) and lane_problems:
            problems.append(f"lane rendered a negative verdict on the evidence (first: {str(lane_problems[0])[:160]})")
        else:
            problems.append("lane rendered a negative verdict on the evidence")
    return result


def run_unified(manifest_path: Path = MANIFEST, repo_root: Path = ROOT) -> dict:
    report = {
        "schema": REPORT_SCHEMA,
        "overall": "not_established",
        "registration_problems": [],
        "lanes": [],
        "coverage": {},
        "boundary": (
            "unified consumer re-check establishes internal consistency of vendored evidence under "
            "independent re-verification per lane — never approval, correctness, adequacy, business "
            "suitability, or semantic equivalence; missing evidence and not_established are never "
            "zero and never success; no single score is produced"
        ),
    }
    problems = report["registration_problems"]

    manifest = load_manifest(manifest_path, problems)
    lanes = []
    if manifest is not None:
        lanes = check_registration(manifest, repo_root, problems)
        required_keys = ("lane_id", "script", "evidence_root", "pin_file", "pin_schema", "recheck_report_schema", "success")
        for lane in lanes:
            if not isinstance(lane, dict) or any(not lane.get(key) for key in required_keys):
                problems.append(f"malformed manifest lane entry (missing or empty required key): {str(lane)[:120]}")
                continue
            shape_problems = validate_success_shape(lane.get("success"))
            if shape_problems:
                for problem in shape_problems:
                    problems.append(f"lane {lane.get('lane_id')!r}: {problem} — malformed success extraction must never execute the lane")
                continue
            report["lanes"].append(run_lane(lane, repo_root))

    counts = {key: 0 for key in OUTCOME_VOCABULARY}
    required_total = 0
    required_verified = 0
    lanes_executed = 0
    for lane in report["lanes"]:
        counts[lane["outcome"]] += 1
        if lane.get("executed"):
            lanes_executed += 1
        if lane["required"]:
            required_total += 1
            if lane["outcome"] == "verified":
                required_verified += 1
    report["coverage"] = {
        "lanes_registered": len(lanes),
        "lanes_run": lanes_executed,
        "required_total": required_total,
        "required_verified": required_verified,
        "verified": counts["verified"],
        "failed": counts["failed"],
        "not_established": counts["not_established"],
        "missing_evidence": counts["missing_evidence"],
    }

    if not problems and required_total > 0 and required_verified == required_total:
        report["overall"] = "verified"
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=None, help="write the report to this path instead of stdout")
    parser.add_argument("--manifest", type=Path, default=MANIFEST, help=argparse.SUPPRESS)
    parser.add_argument("--repo-root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    args = parser.parse_args()
    report = run_unified(args.manifest, args.repo_root)
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered)
    else:
        print(rendered, end="")
    if report["overall"] != "verified":
        print("unified consumer recheck FAILED — see per-lane outcomes, no lane is hidden", file=sys.stderr)
        return 1
    print("unified consumer recheck clean — all required lanes verified", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
