#!/usr/bin/env python3
"""Validate the consumer mutation-operator assessment by exact recomputation."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from scripts import build_consumer_mutation_operators as build
except ModuleNotFoundError:  # direct script execution
    import build_consumer_mutation_operators as build

SCHEMA = "mumei-audit-consumer-pilot.consumer-mutation-operators-validation/v0"


def strict(path: Path):
    def hook(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError("duplicate key")
            out[key] = value
        return out
    return json.loads(path.read_text(), object_pairs_hook=hook)


def exact(a, b) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(exact(a[key], b[key]) for key in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(exact(x, y) for x, y in zip(a, b))
    return a == b


def validate(repo: Path, artifact: Path) -> dict:
    try:
        recorded = strict(artifact)
    except (OSError, ValueError):
        return {"schema": SCHEMA, "outcome": "not_established", "problems": ["strict json unreadable"]}
    try:
        input_problems, expected = build.compute(repo)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return {"schema": SCHEMA, "outcome": "not_established", "problems": ["evidence unreadable: " + type(exc).__name__]}
    problems = list(input_problems)
    if not exact(recorded, expected):
        problems.append("independent recomputation mismatch")
    return {
        "schema": SCHEMA,
        "outcome": "verified" if not problems else "not_established",
        "problems": problems,
        "inventory": {
            "rounds": len(expected.get("rounds", {})),
            "generation_cases": expected.get("totals", {}).get("generation_cases"),
            "exact_mutant_sequence_cases": expected.get("totals", {}).get("exact_mutant_sequence_cases"),
            "rows_compared": expected.get("totals", {}).get("rows_compared"),
            "exact_nonempty_cases": expected.get("totals", {}).get("exact_nonempty_cases"),
            "exact_empty_cases": expected.get("totals", {}).get("exact_empty_cases"),
        },
        "boundary": expected.get("boundary"),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("repo", type=Path)
    parser.add_argument("artifact", type=Path)
    args = parser.parse_args()
    result = validate(args.repo, args.artifact)
    print(json.dumps(result, sort_keys=True))
    return 1 if result["problems"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
