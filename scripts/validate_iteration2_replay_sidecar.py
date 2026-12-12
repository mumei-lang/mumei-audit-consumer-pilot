#!/usr/bin/env python3
"""Validate iteration-2 exact-replay sidecar input closure."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

try:
    import evidence_containment as ec
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import evidence_containment as ec

SCHEMA = "mumei-audit-consumer-pilot.iteration2-replay-sidecar/v0"
RESULT_SCHEMA = "mumei-audit-consumer-pilot.iteration2-replay-sidecar-validation/v0"
COMMAND = ["verify", "--json", "case.mm"]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse(data: bytes, label: str, problems: list[str]):
    def pairs(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise ValueError(f"duplicate key {key}")
            out[key] = value
        return out
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=pairs, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(f"non-finite {x}")))
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
        problems.append(f"{label}: strict JSON parse failed: {error}")
        return None


def exact(obj, keys: set[str], label: str, problems: list[str]) -> bool:
    if not isinstance(obj, dict):
        problems.append(f"{label}: object required")
        return False
    missing = keys - set(obj)
    extra = set(obj) - keys
    if missing or extra:
        problems.append(f"{label}: exact keys violation missing={sorted(missing)} extra={sorted(extra)}")
        return False
    return True


def valid_sha(value) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def resolve(root: Path, rel, label: str, problems: list[str]) -> Path | None:
    if not isinstance(rel, str):
        problems.append(f"{label}: safe relative path required")
        return None
    closure = ec.pin_read_problems(root, rel)
    if closure:
        problems.extend(f"{label}: {message}" for message in closure)
        return None
    path = root / rel
    if not path.is_file():
        problems.append(f"{label}: bytes absent")
        return None
    return path


def validate_pin(obj, root: Path, label: str, problems: list[str]) -> None:
    if not exact(obj, {"path", "sha256", "byte_count"}, label, problems):
        return
    path = resolve(root, obj["path"], label, problems)
    if not valid_sha(obj["sha256"]):
        problems.append(f"{label}.sha256: malformed")
    if not isinstance(obj["byte_count"], int) or isinstance(obj["byte_count"], bool) or obj["byte_count"] < 0:
        problems.append(f"{label}.byte_count: non-negative integer required")
    if path is None:
        return
    data = path.read_bytes()
    if valid_sha(obj["sha256"]) and sha(data) != obj["sha256"]:
        problems.append(f"{label}: sha256 mismatch")
    if isinstance(obj["byte_count"], int) and len(data) != obj["byte_count"]:
        problems.append(f"{label}: byte_count mismatch")


def result_of(problems):
    scope = ["strict sidecar schema exactness", "root-confined byte resolution", "sha256 and byte-count recomputation", "executor/port/witness closure uniqueness", "invocation/platform sandbox contract exactness"]
    return {"schema": RESULT_SCHEMA, "outcome": "verified" if not problems else "not_established", "consumer_verified": scope if not problems else [], "consumer_verification_scope": scope, "producer_declared_not_consumer_verified": ["executor correctness/build provenance", "measurement outcome correctness", "semantic adequacy, correctness, approval, resolution, separation, detection, and semantic equivalence"], "problems": problems}


def validate(sidecar: Path):
    problems: list[str] = []
    # lexical root binding — never .resolve() the sidecar root, which would
    # erase symlink identity before containment decisions
    root = Path(os.path.abspath(sidecar))
    # independent closed tree: whole-tree gate before the first byte read —
    # contamination hard-stops validation with zero tree bytes read
    if ec.bundle_entry_gate(root, "replay sidecar evidence", problems):
        return result_of(problems), 1
    manifest_path = root / "REPLAY_SIDECAR.json"
    if not manifest_path.is_file():
        problems.append("sidecar: REPLAY_SIDECAR.json absent")
        doc = None
    else:
        doc = parse(manifest_path.read_bytes(), "REPLAY_SIDECAR.json", problems)
    if isinstance(doc, dict) and exact(doc, {"schema", "target_bundle", "executor", "ports", "witnesses", "invocation", "platform"}, "sidecar", problems):
        if doc["schema"] != SCHEMA:
            problems.append("sidecar.schema: unknown schema")
        target = doc["target_bundle"]
        if exact(target, {"path", "plan_digest", "producer_revision"}, "target_bundle", problems):
            for key in ("path", "producer_revision"):
                if not isinstance(target[key], str) or not target[key]:
                    problems.append(f"target_bundle.{key}: required")
            if not valid_sha(target["plan_digest"]):
                problems.append("target_bundle.plan_digest: malformed")
        executor = doc["executor"]
        if exact(executor, {"path", "sha256", "byte_count", "binary_version", "source_commit"}, "executor", problems):
            validate_pin({k: executor[k] for k in ("path", "sha256", "byte_count")}, root, "executor", problems)
            if not isinstance(executor["binary_version"], str) or not executor["binary_version"]:
                problems.append("executor.binary_version: required")
            if not isinstance(executor["source_commit"], str) or len(executor["source_commit"]) != 40:
                problems.append("executor.source_commit: malformed")
        ports = doc["ports"]
        seen = set()
        if not isinstance(ports, list) or not ports:
            problems.append("ports: non-empty array required")
        else:
            for i, entry in enumerate(ports):
                label = f"ports[{i}]"
                if not exact(entry, {"id", "run", "buggy", "fixed"}, label, problems):
                    continue
                if not isinstance(entry["id"], str) or not entry["id"] or not isinstance(entry["run"], int) or isinstance(entry["run"], bool) or entry["run"] < 1:
                    problems.append(f"{label}: valid id/run required")
                key = (entry["id"], entry["run"])
                if key in seen:
                    problems.append(f"{label}: duplicate cohort key")
                seen.add(key)
                validate_pin(entry["buggy"], root, f"{label}.buggy", problems)
                validate_pin(entry["fixed"], root, f"{label}.fixed", problems)
        witnesses = doc["witnesses"]
        if exact(witnesses, {"manifest", "entries"}, "witnesses", problems):
            validate_pin(witnesses["manifest"], root, "witnesses.manifest", problems)
            entries = witnesses["entries"]
            wseen = set()
            if not isinstance(entries, list):
                problems.append("witnesses.entries: array required")
            else:
                for i, entry in enumerate(entries):
                    label = f"witnesses.entries[{i}]"
                    if not exact(entry, {"defect_id", "path", "sha256", "byte_count"}, label, problems):
                        continue
                    if not isinstance(entry["defect_id"], str) or not entry["defect_id"]:
                        problems.append(f"{label}.defect_id: required")
                    if entry["defect_id"] in wseen:
                        problems.append(f"{label}: duplicate defect_id")
                    wseen.add(entry["defect_id"])
                    validate_pin({k: entry[k] for k in ("path", "sha256", "byte_count")}, root, label, problems)
        invocation = doc["invocation"]
        if exact(invocation, {"input_filename", "command", "timeout_seconds", "working_directory", "stdout_format"}, "invocation", problems):
            if invocation["input_filename"] != "case.mm" or invocation["command"] != COMMAND or invocation["stdout_format"] != "mumei-verify-json-v0":
                problems.append("invocation: exact verify command contract mismatch")
            if invocation["timeout_seconds"] != 120:
                problems.append("invocation.timeout_seconds: 120 required")
            if invocation["working_directory"] != "consumer-created-empty-temporary-directory":
                problems.append("invocation.working_directory: exact sandbox contract mismatch")
        platform = doc["platform"]
        if exact(platform, {"os", "arch", "environment", "network", "filesystem_writes"}, "platform", problems):
            if not isinstance(platform["os"], str) or not isinstance(platform["arch"], str):
                problems.append("platform: os/arch strings required")
            if platform["environment"] != "clean-allowlist" or platform["network"] != "disabled" or platform["filesystem_writes"] != "temporary-output-root-only":
                problems.append("platform: exact sandbox contract mismatch")
    return result_of(problems), 0 if not problems else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("sidecar", type=Path)
    args = parser.parse_args()
    result, code = validate(args.sidecar)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
