#!/usr/bin/env python3
"""Fail-closed structural validator for consumer release-authenticity reports."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

EXPECTED_SCHEMA = "mumei-audit-consumer-pilot.release-authenticity-verification/v0"
EXPECTED_TAG_RE = re.compile(r"^v[0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z.-]+)?$")
EXPECTED_BOUNDARY = (
    "release artifact integrity, GitHub Actions provenance, and SSH tag authenticity only; "
    "not semantic correctness, review completeness, reproducible-build equivalence, key-holder "
    "identity beyond the repository key-pinning policy, provenance of the supplied mumei checkout, "
    "verifier correctness, defect absence, or production acceptance"
)
VALIDATION_SCHEMA = "mumei-audit-consumer-pilot.release-authenticity-report-validation/v0"
MAX_REPORT_BYTES = 1_000_000
ARTIFACT_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+\.(?:tar\.gz|zip)$")
TOP = {
    "schema",
    "release_tag",
    "inventory_scope",
    "outcome",
    "problems",
    "artifact_row_count",
    "attestation_attempt_count",
    "cargo_version",
    "verifier",
    "digest_pins",
    "boundary",
}
DIGEST_BASE = {"sha256sums_sha256", "artifacts"}
DIGEST_ALLOWED = DIGEST_BASE | {
    "tag_target_commit",
    "origin_main_commit",
    "release_signers_sha256",
    "release_signers_bytes",
}
VERIFIER_KEYS = {"script_sha256", "script_bytes"}
ARTIFACT_KEYS = {"sha256", "bytes"}


def strict_json(path: Path, problems: list[str]) -> Any:
    def hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for key, value in pairs:
            if key in out:
                raise ValueError("duplicate key")
            out[key] = value
        return out

    def reject_constant(value: str) -> None:
        raise ValueError(f"non-JSON constant {value}")

    try:
        with path.open("rb") as handle:
            raw = handle.read(MAX_REPORT_BYTES + 1)
        if len(raw) > MAX_REPORT_BYTES:
            problems.append("artifact exceeds maximum report byte size")
            return None
        return json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=hook,
            parse_constant=reject_constant,
        )
    except (OSError, UnicodeDecodeError, ValueError, RecursionError):
        problems.append("artifact unreadable strict json")
        return None


def is_int(value: Any) -> bool:
    return type(value) is int


def non_negative_int(value: Any) -> bool:
    return is_int(value) and value >= 0


def is_sha256(value: Any) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(char in "0123456789abcdef" for char in value)


def nullable_sha256(value: Any) -> bool:
    return value is None or is_sha256(value)


def is_commit(value: Any) -> bool:
    return isinstance(value, str) and len(value) == 40 and all(char in "0123456789abcdef" for char in value)


def exact_keys(value: Any, keys: set[str], label: str, problems: list[str]) -> bool:
    if not isinstance(value, dict):
        problems.append(f"{label}: object required")
        return False
    if set(value) != keys:
        problems.append(f"{label}: exact keys violation")
        return False
    return True


def validate_report(doc: Any, problems: list[str]) -> None:
    if not exact_keys(doc, TOP, "artifact", problems):
        return
    if doc["schema"] != EXPECTED_SCHEMA:
        problems.append("schema mismatch")
    if not isinstance(doc["release_tag"], str) or not EXPECTED_TAG_RE.fullmatch(doc["release_tag"]):
        problems.append("release_tag: semantic version tag required")
    if doc["inventory_scope"] not in {"complete", "partial"}:
        problems.append("inventory_scope: complete or partial required")
    if doc["outcome"] not in {"verified", "not_established"}:
        problems.append("outcome: verified or not_established required")
    problems_value = doc["problems"]
    if not isinstance(problems_value, list) or any(not isinstance(problem, str) or not problem for problem in problems_value):
        problems.append("problems: array of non-empty strings required")
        problem_count = 0
    else:
        problem_count = len(problems_value)
    if doc["outcome"] == "verified" and problem_count != 0:
        problems.append("verified outcome must have zero problems")
    if doc["outcome"] == "not_established" and problem_count == 0:
        problems.append("not_established outcome must retain at least one problem")
    if not non_negative_int(doc["artifact_row_count"]):
        problems.append("artifact_row_count: non-negative integer required")
    if not non_negative_int(doc["attestation_attempt_count"]):
        problems.append("attestation_attempt_count: non-negative integer required")
    if doc["cargo_version"] is not None and (not isinstance(doc["cargo_version"], str) or not doc["cargo_version"]):
        problems.append("cargo_version: null or non-empty string required")
    verifier = doc["verifier"]
    if verifier is not None and exact_keys(verifier, VERIFIER_KEYS, "verifier", problems):
        if not is_sha256(verifier["script_sha256"]):
            problems.append("verifier.script_sha256: lowercase sha256 required")
        if not non_negative_int(verifier["script_bytes"]):
            problems.append("verifier.script_bytes: non-negative integer required")
    digest_pins = doc["digest_pins"]
    if not isinstance(digest_pins, dict):
        problems.append("digest_pins: object required")
        return
    if not DIGEST_BASE.issubset(digest_pins) or not set(digest_pins).issubset(DIGEST_ALLOWED):
        problems.append("digest_pins: closed key set violation")
        return
    if not nullable_sha256(digest_pins["sha256sums_sha256"]):
        problems.append("digest_pins.sha256sums_sha256: null or lowercase sha256 required")
    artifacts = digest_pins["artifacts"]
    artifact_count = 0
    if not isinstance(artifacts, dict):
        problems.append("digest_pins.artifacts: object required")
    else:
        artifact_count = len(artifacts)
        for name, artifact in artifacts.items():
            if not isinstance(name, str) or not ARTIFACT_NAME_RE.fullmatch(name):
                problems.append(f"digest_pins.artifacts key {name!r}: release archive name required")
                continue
            if exact_keys(artifact, ARTIFACT_KEYS, f"digest_pins.artifacts.{name}", problems):
                if not is_sha256(artifact["sha256"]):
                    problems.append(f"digest_pins.artifacts.{name}.sha256: lowercase sha256 required")
                if not non_negative_int(artifact["bytes"]):
                    problems.append(f"digest_pins.artifacts.{name}.bytes: non-negative integer required")
    if is_int(doc["artifact_row_count"]) and doc["artifact_row_count"] < artifact_count:
        problems.append("artifact_row_count is smaller than digest-pinned artifact count")
    if is_int(doc["attestation_attempt_count"]):
        valid_attempt_counts = {artifact_count, artifact_count + 1}
        if digest_pins["sha256sums_sha256"] is not None:
            valid_attempt_counts = {artifact_count + 1}
        if doc["attestation_attempt_count"] not in valid_attempt_counts:
            problems.append("attestation_attempt_count must equal artifact count plus optional SHA256SUMS attempt")
    for key in ("tag_target_commit", "origin_main_commit"):
        if key in digest_pins and not is_commit(digest_pins[key]):
            problems.append(f"digest_pins.{key}: lowercase commit object id required")
    if "release_signers_sha256" in digest_pins and not is_sha256(digest_pins["release_signers_sha256"]):
        problems.append("digest_pins.release_signers_sha256: lowercase sha256 required")
    if "release_signers_bytes" in digest_pins and not non_negative_int(digest_pins["release_signers_bytes"]):
        problems.append("digest_pins.release_signers_bytes: non-negative integer required")
    problem_entries = problems_value if isinstance(problems_value, list) else []
    if verifier is None and "verifier script bytes are unavailable for digest pinning" not in problem_entries:
        problems.append("missing verifier digest pin must retain its exact problem evidence")
    if doc["boundary"] != EXPECTED_BOUNDARY:
        problems.append("boundary mismatch")
    if doc["outcome"] == "verified":
        if verifier is None:
            problems.append("verified outcome requires verifier script digest pin")
        if not isinstance(doc["cargo_version"], str) or not doc["cargo_version"]:
            problems.append("verified outcome requires cargo_version")
        elif isinstance(doc["release_tag"], str) and EXPECTED_TAG_RE.fullmatch(doc["release_tag"]) and doc["cargo_version"] != doc["release_tag"].removeprefix("v"):
            problems.append("verified outcome cargo_version does not match release tag")
        for key in ("tag_target_commit", "origin_main_commit", "release_signers_sha256", "release_signers_bytes"):
            if key not in digest_pins:
                problems.append(f"verified outcome requires digest_pins.{key}")
        if digest_pins["sha256sums_sha256"] is None:
            problems.append("verified outcome requires SHA256SUMS.txt digest pin")
        if artifact_count == 0:
            problems.append("verified outcome requires at least one digest-pinned artifact")
        if doc["inventory_scope"] == "complete" and is_int(doc["artifact_row_count"]) and doc["artifact_row_count"] != artifact_count:
            problems.append("complete verified inventory must digest-pin every SHA256SUMS artifact row")
        if is_int(doc["attestation_attempt_count"]) and doc["attestation_attempt_count"] != artifact_count + 1:
            problems.append("verified outcome requires SHA256SUMS plus every covered artifact attestation attempt")


def validate(path: Path) -> dict[str, Any]:
    problems: list[str] = []
    doc = strict_json(path, problems)
    if doc is not None:
        validate_report(doc, problems)
    return {
        "schema": VALIDATION_SCHEMA,
        "outcome": "verified" if not problems else "not_established",
        "problems": problems,
        "boundary": "release-authenticity report structure only; never release correctness, verifier correctness, attestation truth, semantic equivalence, adequacy, approval, defect absence, or production acceptance",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("artifact", type=Path)
    args = parser.parse_args()
    result = validate(args.artifact)
    print(json.dumps(result, sort_keys=True))
    return 1 if result["problems"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
