#!/usr/bin/env python3
"""Unified semantic trust rollup for the consumer pilot (consumer-pilot#102).

Consumes only machine-readable outputs of consumer lanes — never producer
code, never network — and emits one machine-readable rollup artifact that
separates what the consumer independently re-derived from what remains
producer-declared, assumed, or not established. Design rules:

- no single score: per-lane and per-class counts with visible denominators,
  uncovered lanes listed explicitly;
- lane outcome verification stays separate from semantic classification —
  a verified lane never implies semantic correctness, approval or adequacy;
- lanes without edge-level semantic exports are ``not_established`` for
  semantic rollup coverage, never inferred stronger;
- digest equality is byte/content identity only and never upgrades semantic
  meaning; vocabulary drift fails closed.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

ROLLUP_SCHEMA = "mumei-audit-consumer-pilot.semantic-trust-rollup/v0"
LANE_EXPORT_SCHEMA = "mumei-audit-consumer-pilot.lane-semantic-export/v0"

# pinned cross-lane semantic vocabulary, consistent with the migration trust
# report taxonomy — unknown classes are never absorbed, they fail closed
SEMANTIC_VOCABULARY = (
    "content_identity",
    "finite_observation",
    "producer_declared",
    "assumed_correspondence",
    "translation_validation",
    "semantic_equality",
    "unsupported",
    "not_established",
)

# classes the consumer independently re-derives byte/content-level — the
# only classes that may ever appear in the independently-established counts
INDEPENDENTLY_REDERIVED_CLASSES = frozenset(
    {"content_identity", "finite_observation", "translation_validation", "semantic_equality"}
)

APPROVAL_VOCABULARY = ("approv", "correct", "adequa", "verified_semantics", "score")


def _run_lane(script: Path, *extra_args: str) -> tuple[dict | None, str]:
    """Run one consumer lane and parse its machine-readable stdout report."""
    try:
        proc = subprocess.run(
            [sys.executable, str(script), *extra_args],
            capture_output=True, text=True, timeout=900, cwd=ROOT,
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        return None, f"lane execution failed — fail closed: {type(exc).__name__}"
    try:
        return json.loads(proc.stdout), ""
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None, "lane output unparseable — fail closed, never silently omitted"


def build_rollup(*, lane_runner=None) -> dict:
    """Build the unified semantic trust rollup. ``lane_runner`` is injectable
    for tests; the default runs the real consumer lane subprocesses."""
    problems: list[str] = []
    run = lane_runner or _run_lane

    migration_report, err = run(ROOT / "scripts" / "recheck_migration_trust_report.py", "--json")
    if migration_report is None:
        problems.append(f"migration-trust-report lane unavailable: {err}")

    rollup_lanes: dict[str, dict] = {}
    if isinstance(migration_report, dict):
        for lane, lane_report in sorted((migration_report.get("lanes") or {}).items()):
            rollup_lanes[lane] = _classify_migration_lane(lane, lane_report, problems)

    # every other registered unified lane is enumerated explicitly: their
    # outcome is consumed from the one-command runner, but without an
    # edge-level semantic export their rollup coverage is not_established —
    # never inferred stronger, never silently omitted
    unified_report, unified_err = run(ROOT / "scripts" / "run_consumer_recheck.py")  # prints the json report to stdout by default
    if isinstance(unified_report, dict):
        unified_lanes = unified_report.get("lanes")
        if not isinstance(unified_lanes, list):
            problems.append("unified report lanes malformed — fail closed, never silently omitted")
            unified_lanes = []
        for lane_data in unified_lanes:
            if not isinstance(lane_data, dict) or not lane_data.get("lane_id"):
                problems.append("unified lane entry malformed — fail closed")
                continue
            lane_id = str(lane_data["lane_id"])
            outcome = lane_data.get("outcome")
            key = f"lane:{lane_id}"
            if lane_id == "migration-trust-report":
                # aggregate lane: its semantic content IS the child migration
                # rows'. composing coverage from children is honest — the
                # aggregate re-derives nothing independently beyond them, and
                # the composition never inflates: worst child state wins
                rollup_lanes[key] = _compose_aggregate_lane(
                    lane_id, outcome, lane_data, rollup_lanes, problems
                )
            elif isinstance(lane_data.get("semantic"), dict):
                rollup_lanes[key] = _classify_lane_export(
                    key, outcome, lane_data["semantic"], problems
                )
            else:
                rollup_lanes[key] = {
                    "lane_outcome": outcome,
                    "outcome_semantics_separation": (
                        "the lane outcome verifies internal consistency of vendored bytes — "
                        "it implies nothing about semantic correctness"
                    ),
                    "semantic_coverage": "not_established",
                    "semantic_coverage_reason": (
                        "this lane exposes no edge-level semantic export — coverage is not_established "
                        "regardless of lane outcome, never zero and never inferred"
                    ),
                    "per_class": {},
                    "independently_rederived": {},
                    "producer_declared_present": [],
                    "assumed_correspondence_present": [],
                    "not_established_edges": [],
                }
    else:
        problems.append(f"unified lane outcomes unavailable: {unified_err}")

    lanes = {
        "schema": ROLLUP_SCHEMA,
        "boundary": (
            "semantic classification is evidence-edge bookkeeping only — never approval, "
            "correctness, adequacy, semantic equivalence of implementations, or producer "
            "honesty; digest equality is byte/content identity; lane outcome verification "
            "is internal consistency under the consumer harness; absence of edge metadata "
            "is not_established, never zero coverage"
        ),
        "problems": problems,
        "lanes": rollup_lanes,
        "uncovered_lanes": _uncovered_lanes(rollup_lanes),
    }
    return lanes


def _classify_migration_lane(lane: str, lane_report: object, problems: list[str]) -> dict:
    """Classify one migration lane's semantic export. Never upgrades:
    producer-declared stays producer-declared even when digest identity
    holds; assumed correspondence stays visibly assumed.

    Terminal-state honesty: any lane-local taxonomy validation problem
    degrades coverage to ``invalid`` — a taxonomy-invalid lane never keeps
    an ``established`` coverage flag, because the flag itself would be an
    overclaim even though the problems list already fails the rollup."""
    lane_problems: list[str] = []

    def lane_fail(message: str) -> None:
        lane_problems.append(message)
        problems.append(message)
    base = {
        "lane_outcome": lane_report.get("status") if isinstance(lane_report, dict) else None,
        "outcome_semantics_separation": (
            "the lane outcome verifies internal consistency of vendored bytes — "
            "it implies nothing about semantic correctness"
        ),
        "semantic_coverage": "not_established",
        "per_class": {},
        "independently_rederived": {},
        "producer_declared_present": [],
        "assumed_correspondence_present": [],
        "not_established_edges": [],
    }
    if not isinstance(lane_report, dict):
        lane_fail(f"{lane}: lane report malformed — semantic coverage not_established")
        return {**base, "semantic_coverage": "invalid"}
    export = lane_report.get("semantic")
    if not isinstance(export, dict) or export.get("schema") != LANE_EXPORT_SCHEMA:
        # a verified lane without semantic edge metadata is honestly
        # not_established for rollup coverage — never inferred stronger
        problems.append(
            f"{lane}: no edge-level semantic export — semantic coverage not_established regardless of lane outcome"
        )
        return base  # missing export is honest absence, not taxonomy invalidity

    per_class: dict[str, dict[str, int]] = {
        cls: {"established": 0, "failed": 0, "present": 0, "not_established": 0}
        for cls in SEMANTIC_VOCABULARY
    }
    independently: dict[str, int] = {cls: 0 for cls in sorted(INDEPENDENTLY_REDERIVED_CLASSES)}
    producer_declared: list[str] = []
    assumed: list[str] = []
    gaps: list[str] = []

    edges = export.get("edges")
    if not isinstance(edges, list):
        lane_fail(f"{lane}: semantic export edges malformed — fail closed")
        return {**base, "semantic_coverage": "invalid"}
    for edge in edges:
        if not isinstance(edge, dict):
            lane_fail(f"{lane}: semantic edge entry malformed — fail closed")
            continue
        cls = edge.get("edge_class")
        if cls not in SEMANTIC_VOCABULARY:
            lane_fail(
                f"{lane}: edge {edge.get('name')!r} class {cls!r} outside the pinned semantic vocabulary — "
                "taxonomy drift fails closed, never upgraded"
            )
            continue
        layer = edge.get("layer")
        if layer == "digest":
            if "present" in edge:
                lane_fail(
                    f"{lane}: digest edge {edge.get('name')!r} carries a present key — layer key shapes never mix, fail closed"
                )
                continue
            if not isinstance(edge.get("established"), bool):
                lane_fail(
                    f"{lane}: digest edge {edge.get('name')!r} missing boolean established — digest edges must carry exactly the digest key shape"
                )
                continue
            if cls != "content_identity":
                # digest-layer edges are byte/content identity only — a
                # digest edge carrying any semantic class is byte identity
                # laundering into semantic meaning, never absorbed
                lane_fail(
                    f"{lane}: digest edge {edge.get('name')!r} carries class {cls!r} — "
                    "digest-layer edges are content identity only, byte identity never upgrades semantic meaning"
                )
                continue
            state = "established" if edge.get("established") else "failed"
            per_class[cls][state] += 1
            if edge.get("established"):
                independently[cls] += 1
        elif layer == "semantic":
            if cls == "content_identity":
                lane_fail(
                    f"{lane}: semantic edge {edge.get('name')!r} classified content_identity — pinning bytes never establishes content meaning, fail closed"
                )
                continue
            if "established" in edge:
                lane_fail(
                    f"{lane}: semantic edge {edge.get('name')!r} carries an established key — presence is never establishment, fail closed"
                )
                continue
            if not isinstance(edge.get("present"), bool):
                lane_fail(
                    f"{lane}: semantic edge {edge.get('name')!r} missing boolean present — semantic edges must carry exactly the semantic key shape"
                )
                continue
            per_class[cls]["present"] += int(bool(edge.get("present")))
            if edge.get("present") and cls == "producer_declared":
                producer_declared.append(str(edge.get("name")))
            if edge.get("present") and cls == "assumed_correspondence":
                assumed.append(str(edge.get("name")))
        else:
            lane_fail(
                f"{lane}: edge {edge.get('name')!r} layer {layer!r} outside digest/semantic — the two layers must stay distinct, fail closed"
            )

    for gap in export.get("edges_not_established") or []:
        if isinstance(gap, dict):
            cls = gap.get("edge_class")
            if cls in SEMANTIC_VOCABULARY:
                gaps.append(str(gap.get("name")))
                per_class[cls]["not_established"] += 1
            else:
                lane_fail(f"{lane}: gap {gap.get('name')!r} class outside vocabulary — fail closed")

    if lane_problems:
        coverage = "invalid"
    elif not edges:
        # an empty export establishes nothing — absence is never a pass
        coverage = "not_established"
        problems.append(f"{lane}: semantic export has no edges — empty coverage is not_established, never a pass")
    else:
        coverage = "established"
    return {
        **base,
        "semantic_coverage": coverage,
        "lane_validation_problems": lane_problems,
        "per_class": per_class,
        "independently_rederived": independently,
        "producer_declared_present": sorted(producer_declared),
        "assumed_correspondence_present": sorted(assumed),
        "not_established_edges": sorted(gaps),
    }


def _empty_lane_coverage(outcome) -> dict:
    return {
        "lane_outcome": outcome,
        "outcome_semantics_separation": (
            "the lane outcome verifies internal consistency of vendored bytes — "
            "it implies nothing about semantic correctness"
        ),
        "semantic_coverage": "not_established",
        "per_class": {},
        "independently_rederived": {},
        "producer_declared_present": [],
        "assumed_correspondence_present": [],
        "not_established_edges": [],
    }


def _classify_lane_export(key: str, outcome, export: dict, problems: list[str]) -> dict:
    """Classify one unified lane's own semantic export with the same strict
    layer/key validation as the migration rows."""
    fake_report = {"status": outcome, "semantic": export}
    classified = _classify_migration_lane(key, fake_report, problems)
    classified["lane_outcome"] = outcome
    return classified


def _compose_aggregate_lane(lane_id: str, outcome, lane_data: dict, rollup_lanes: dict, problems: list[str]) -> dict:
    """Compose the migration-trust-report aggregate lane's coverage from its
    child migration rows. Never inflates: the composition is worst-child-wins
    and the derivation is explicit — the aggregate independently re-derives
    nothing beyond what the child rows already expose."""
    child_keys = ["real_migration_easter3", "real_migration_payment_ledger", "real_migration_ymd2ord"]
    states = {k: (rollup_lanes.get(k) or {}).get("semantic_coverage") for k in child_keys}
    base = _empty_lane_coverage(outcome)
    base["composition"] = "composed-of-child-rows — no independent edge re-derivation beyond the child migration rows"
    base["child_coverage"] = states
    if any(state == "invalid" for state in states.values()):
        base["semantic_coverage"] = "invalid"
    elif all(state == "established" for state in states.values()):
        base["semantic_coverage"] = "established"
        # the aggregate exposes no edges of its own — per-class counts stay
        # with the child rows, never double-counted here
    elif all(state in {"established", "not_established"} for state in states.values()) and any(states.values()):
        base["semantic_coverage"] = "not_established"
    else:
        base["semantic_coverage"] = "not_established"
    return base


def _uncovered_lanes(rollup_lanes: dict) -> list[str]:
    """Lanes with no semantic rollup coverage — explicit, never hidden."""
    return sorted(
        lane for lane, data in rollup_lanes.items() if data.get("semantic_coverage") != "established"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    rollup = build_rollup()
    rendered = json.dumps(rollup, indent=2, sort_keys=True) + "\n"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered)
    else:
        print(rendered, end="")
    if rollup["problems"]:
        print("semantic trust rollup FAILED", file=sys.stderr)
        return 1
    print("semantic trust rollup clean", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
