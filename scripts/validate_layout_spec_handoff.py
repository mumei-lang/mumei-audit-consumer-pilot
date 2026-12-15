#!/usr/bin/env python3
"""Recheck a pinned producer layout inventory and the consumer's explicit binding."""

import argparse
import hashlib
import json
import os
import re
from pathlib import Path, PurePosixPath

import assess_semantic_copy_canonical_alignment as alignment
import evidence_containment as ec

PRODUCER = "mumei-lang/mumei-demo"
COMMIT = "238a1576c6ef3b8a1a5b6a45fb01575c993c7121"
BUNDLE = f"evidence/schema-registry/layout-spec-handoff/{COMMIT}"
PROFILE = "profiles/layout-spec-compatibility/v0.json"
PIN = "PINNED_SOURCE.json"
REGISTRY = "schemas/registry.json"
MANIFEST = "schemas/layout-spec-manifest.json"
MANIFEST_ID = "mumei-demo.layout-spec-manifest/v0"
SELF_SPEC = "docs/schemas/layout-spec-manifest-v0.md"
SEMANTIC_COPY_ID = "mumei-demo.iteration2-semantic-copy-measurement/v0"
VALIDATOR = "scripts/assess_semantic_copy_canonical_alignment.py"
PROVENANCE_VALIDATOR = "scripts/validate_lane_c_schema_v2_provenance_live.py"
GENERATION_VALIDATOR = "scripts/recheck_iteration2_generation_evidence.py"
ITERATION2_V2_VALIDATOR = "scripts/recheck_iteration2_v2_evidence.py"
ITERATION2_PROTOCOL_VALIDATOR = "scripts/recheck_iteration2_v2_evidence_v1.py"
ITERATION2_REPLAY_VALIDATOR = "scripts/replay_iteration2_measurement_stage01.py"
# Consumer-reviewed spec revisions. Do not derive these from the profile or producer bundle.
REVIEWED_LAYOUTS = {
    "mumei-demo.iteration2-candidate-manifest/v0": (
        GENERATION_VALIDATOR,
        "docs/schemas/iteration2-candidate-manifest-v0.md",
        "168393f4aff0b8a3b5d7ec9195fc60920fdf94bbc7363fb57b669f100669974b",
    ),
    "mumei-demo.iteration2-candidate/v1": (
        GENERATION_VALIDATOR,
        "docs/schemas/iteration2-candidate-v1.md",
        "d30e4f7c362d5662dc5b07b2673ae19ef7109a8416a064408ca5489495bf44a1",
    ),
    "mumei-demo.iteration2-classification/v2": (
        ITERATION2_V2_VALIDATOR,
        "docs/schemas/iteration2-classification-v2.md",
        "2bf5fb4263fc22a671a1ded4bbba299ba0773f48218279b2751035f1c1e50781",
    ),
    "mumei-demo.iteration2-evaluation-plan/v2": (
        ITERATION2_V2_VALIDATOR,
        "docs/schemas/iteration2-evaluation-plan-v2.md",
        "8cb72ebcda95aa866476172eb9456b227bbfcba4dee795d00b735c0741a9cfa9",
    ),
    "mumei-demo.iteration2-generation-evidence/v0": (
        GENERATION_VALIDATOR,
        "docs/schemas/iteration2-generation-evidence-v0.md",
        "76b576be0f83879f3ee9f6fa96d38a496ec07549339a54bb400620f2d31d6d0c",
    ),
    "mumei-demo.iteration2-generation-policy/v0": (
        GENERATION_VALIDATOR,
        "docs/schemas/iteration2-generation-policy-v0.md",
        "539823bbdd3edfd92a39b432ee4400bbe52f8d3b0dbc0cf02d3247c9090a00a6",
    ),
    "mumei-demo.iteration2-generation-refusals/v0": (
        ITERATION2_V2_VALIDATOR,
        "docs/schemas/iteration2-generation-refusals-v0.md",
        "b4fdd824085e9bbab4441abb5886f253202ca75c37e8742a3489b393d29d415a",
    ),
    "mumei-demo.baseline-witness-retention-evaluation/v0": (
        ITERATION2_V2_VALIDATOR,
        "docs/schemas/baseline-witness-retention-evaluation-v0.md",
        "a9be346715fefbcb0f64c60f3ccbee010aa38a183d6dcf23fa30b20070753c98",
    ),
    "mumei-demo.iteration2-invalidation-record/v0": (
        ITERATION2_PROTOCOL_VALIDATOR,
        "docs/schemas/iteration2-invalidation-record-v0.md",
        "104d35c195da33dc02d59d53e41b3061ef379d33ea55c1682f6be9f2c402ccca",
    ),
    "mumei-demo.iteration2-measurement-manifest/v0": (
        ITERATION2_PROTOCOL_VALIDATOR,
        "docs/schemas/iteration2-measurement-manifest-v0.md",
        "d6bf5eefbce464dae9aec180b8d45011b988a03f8bbeae1568d2ac7c3e55b4e2",
    ),
    "mumei-demo.iteration2-measurement-report/v1": (
        ITERATION2_V2_VALIDATOR,
        "docs/schemas/iteration2-measurement-report-v1.md",
        "fdd8362272819c3e9e50815c62f5df452e62ba9f74ada582386c62cb92603fb9",
    ),
    "mumei-demo.iteration2-replay-sidecar/v0": (
        ITERATION2_REPLAY_VALIDATOR,
        "docs/schemas/iteration2-replay-sidecar-v0.md",
        "c07420ec1f753dff9588b7a942a1a35436407f2095e0faad43010bd376dc8c10",
    ),
    "mumei-demo.iteration2-row-evidence/v0": (
        ITERATION2_REPLAY_VALIDATOR,
        "docs/schemas/iteration2-row-evidence-v0.md",
        "d6a487b4be8da5a407be68e9b2266d052d080ab6892c61dba385837eccb3282e",
    ),
    "mumei-demo.replacement-implementation-recheck/v0": (
        ITERATION2_V2_VALIDATOR,
        "docs/schemas/replacement-recheck-family.md",
        "b78cefa2f5ce51ae66ba1dde58f445bf28f35ec7c387c5a73f259e8d97f3ef9f",
    ),
    "mumei-demo.replay-sidecar-reconstruction/v0": (
        "scripts/validate_replay_sidecar_recheck.py",
        "docs/schemas/replay-sidecar-reconstruction-v0.md",
        "19b1d91b6e23047e42e2512ed5f4181c13300d98b5309cf40fbdfc03f718f0d7",
    ),
    "mumei-demo.replay-witness-evaluation/v0": (
        ITERATION2_V2_VALIDATOR,
        "docs/schemas/iteration2-machinery-family.md",
        "a1ddbdbb7d819430ecc33d9793a191566724dda88fb0b703c53ba19c53425722",
    ),
    "mumei-demo.replay-witness-evaluation/v1": (
        ITERATION2_V2_VALIDATOR,
        "docs/schemas/iteration2-machinery-family.md",
        "a1ddbdbb7d819430ecc33d9793a191566724dda88fb0b703c53ba19c53425722",
    ),
    "mumei-demo.openrouter-preflight/v0": (
        "scripts/validate_openrouter_preflight_forward_capture.py",
        "docs/schemas/openrouter-preflight-v0.md",
        "a35512aa6640876ce7c5cabb372bc12512a9d6363c8555ca306f2b741ec0f939",
    ),
    "mumei-demo.lane-c-cache-policy/v0": (
        PROVENANCE_VALIDATOR,
        "docs/schemas/lane-c-cache-policy-v0.md",
        "23b391a6faee2a6c983f1f1263ae5959b80f3af9d8e06086753d2e2716af1a7f",
    ),
    "mumei-demo.lane-c-llm-provenance-binding/v1": (
        PROVENANCE_VALIDATOR,
        "docs/schemas/lane-c-llm-provenance-binding-v1.md",
        "a7485870b4b8344b3837d23108b9b5548e77ae383cc0a7163884280131ed6307",
    ),
    "mumei-demo.oss-positive-control-target-manifest/v0": (
        "scripts/validate_starlette_positive_control_form_limit.py",
        "docs/schemas/oss-positive-control-target-manifest-v0.md",
        "51d07f07b9c6a0ba8d26a3f7fc3e44cdb4a335995141f0f7dce51176c6cd99b4",
    ),
    "mumei-demo.oss-positive-control-target-manifest/v1": (
        "scripts/validate_werkzeug_positive_control_multipart_limit.py",
        "docs/schemas/oss-positive-control-target-manifest-v1.md",
        "ecaa43c58957a830b7448a01b40fdf12f325304edbc1c89eb64f16cf002b9ec7",
    ),
    "mumei-demo.migration-readiness/v0": (
        "scripts/recheck_migration_readiness.py",
        "docs/schemas/migration-readiness-v0.md",
        "542518ccb6e45e85083b3950e04b3e6f69c1534c0ec8c0c4f4efb72509558493",
    ),
    "mumei-demo.migration-trust-report/v0": (
        "scripts/recheck_migration_trust_report.py",
        "docs/schemas/migration-family-d7.md",
        "b0fe6a978ec1d1527d3561d388602b92159dea66ddb3c316de684ad3dac9d4dc",
    ),
    "mumei-demo.payment-readiness/v0": (
        "scripts/recheck_payment_readiness.py",
        "docs/schemas/migration-family-d7.md",
        "b0fe6a978ec1d1527d3561d388602b92159dea66ddb3c316de684ad3dac9d4dc",
    ),
    "mumei-demo.requirement-traceability-slice/v0": (
        "scripts/recheck_migration_readiness.py",
        "docs/schemas/requirement-traceability-slice-v0.md",
        "db5f781080b8aa9e354ceed590d6b0a400175f011308620aadc36a5b27c7b073",
    ),
    "mumei-demo.easter3-mutation-controls/v0": (
        "scripts/recheck_migration_readiness.py",
        "docs/schemas/ymd2ord-evidence-family-v0.md",
        "69730a8017c0bb8ce1facf749ea5bd56fe5d55f88224338efcd34054b4a5d96f",
    ),
    "mumei-demo.ymd2ord-mutation-controls/v0": (
        "scripts/recheck_migration_readiness.py",
        "docs/schemas/ymd2ord-evidence-family-v0.md",
        "69730a8017c0bb8ce1facf749ea5bd56fe5d55f88224338efcd34054b4a5d96f",
    ),
    "mumei-demo.decision-actor-policy/v0": (
        "scripts/validate_decision_evidence.py",
        "docs/schemas/decision-actor-policy-v0.md",
        "e00bd4a91007e3c84144ef242af71a8f1e0b5a942a7b98eb67eb32ea82802532",
    ),
    "mumei-demo.external-decision-event/v0": (
        "scripts/validate_decision_evidence.py",
        "docs/schemas/external-decision-event-v0.md",
        "0fe8d945e10478e17f3646d419c565fee88833e4e9103ea94e7f2aa3e98e3b3e",
    ),
    "mumei-demo.human-decision-application/v0": (
        "scripts/recheck_decision_application.py",
        "docs/schemas/human-decision-application-v0.md",
        "c7f5ef91f2d8a20fce4206097e3fc9068f1d9201341b41beda4a72831529d72e",
    ),
    "mumei-demo.human-decision-packet/v0": (
        "scripts/recheck_decision_packets.py",
        "docs/schemas/human-decision-packet-v0.md",
        "abac64fb9b4e30261d69270cfa096f03fd3ead354dd64c719bb61ce8b2ac93ec",
    ),
    "mumei-demo.human-decision-command/v0": (
        "scripts/recheck_decision_application.py",
        "docs/schemas/human-decision-command.md",
        "5b6367dac3326fd29d443ae35c0ecdf87ce60e3011dc0183a40f422298692240",
    ),
    "mumei-demo.human-decision-command/v1": (
        "scripts/recheck_decision_application.py",
        "docs/schemas/human-decision-command.md",
        "5b6367dac3326fd29d443ae35c0ecdf87ce60e3011dc0183a40f422298692240",
    ),
    "mumei-demo.human-decision-command/v2": (
        "scripts/recheck_decision_application.py",
        "docs/schemas/human-decision-command.md",
        "5b6367dac3326fd29d443ae35c0ecdf87ce60e3011dc0183a40f422298692240",
    ),
    "mumei-demo.execution-log-chain/v0": (
        "scripts/validate_round7_byte_import_recheck.py",
        "docs/schemas/execution-log-chain-v0.md",
        "68025fdff55ac16cbc842ad50c3b4e06d8311a8bd959bb1466ff7cc577d34f3a",
    ),
    "mumei-demo.negative-domain-mutation-sensitivity/v0": (
        "scripts/validate_independent_reverification_edge_reduction.py",
        "docs/schemas/negative-domain-mutation-sensitivity-v0.md",
        "e3884ea7457f54d5e87a32fbbb1c5fea4d90b0fc8765fd960f84e55bb513fa53",
    ),
    "mumei-demo.ymd2ord-agent-spec-quality/v0": (
        "scripts/recheck_ymd2ord_pack.py",
        "docs/schemas/ymd2ord-evidence-family-v0.md",
        "69730a8017c0bb8ce1facf749ea5bd56fe5d55f88224338efcd34054b4a5d96f",
    ),
    "mumei-demo.easter3-evidence-pack/v0": (
        "scripts/recheck_easter3_pack.py",
        "docs/schemas/lane-evidence-pack-family-v0.md",
        "8a181b7621ca4539df2859c4511c286211b678c856d12a2db5991e7bc72458e0",
    ),
    "mumei-demo.payment-ledger-evidence-pack/v0": (
        "scripts/recheck_payment_ledger_pack.py",
        "docs/schemas/lane-evidence-pack-family-v0.md",
        "8a181b7621ca4539df2859c4511c286211b678c856d12a2db5991e7bc72458e0",
    ),
    "mumei-demo.decision-refinement-rehearsal/v0": (
        "scripts/recheck_decision_refinement_rehearsal.py",
        "docs/schemas/decision-refinement-rehearsal-v0.md",
        "8816821a4f9ca6732ee604decdcb3624319b45454209ed7f2ce257b5db15e55b",
    ),
    "mumei-demo.human-decision-ingestion/v0": (
        "scripts/recheck_human_decision_ingestion.py",
        "docs/schemas/human-decision-ingestion-v0.md",
        "f7c5496e2bd43b748615a189b45fa6d9a4e352314ff2f3b71fa279d61b56ce94",
    ),
}
PIN_SCHEMA = "mumei-audit-consumer-pilot.layout-spec-handoff-pin/v0"
PROFILE_SCHEMA = "mumei-audit-consumer-pilot.layout-spec-compatibility/v0"
REPORT_SCHEMA = "mumei-audit-consumer-pilot.layout-spec-handoff-validation/v0"
BOUNDARY = (
    "Byte inventory and named consumer digest binding only; never producer authentication, "
    "correctness, adequacy, semantic equivalence, human approval or production acceptance."
)
SHA256 = re.compile(r"[0-9a-f]{64}")
SHA1 = re.compile(r"[0-9a-f]{40}")
SCHEMA_ID = re.compile(r"mumei-demo\.[a-zA-Z0-9._-]+/v[0-9]+")


def require(condition, problem):
    if not condition:
        raise ValueError(problem)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def reject_number(_):
    raise ValueError("floating-point or non-finite JSON number")


def strict_json(raw, label):
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                          parse_float=reject_number, parse_constant=reject_number)
    except (ValueError, RecursionError) as exc:
        raise ValueError(f"{label}: invalid strict JSON: {exc}") from exc


def exact(obj, keys, label):
    require(isinstance(obj, dict) and obj.keys() == set(keys.split()), f"{label}: unexpected key set")


def matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def spec_path(value):
    return (ec.strict_relpath_prefixed(value, ("docs/",)) is not None
            and value.isprintable() and value.endswith(".md"))


def size(value):
    return type(value) is int and value >= 0


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(root, path):
    problems = []
    raw = ec.guarded_fixed_read_bytes(root, path, path, problems)
    require(raw is not None, "; ".join(problems) if problems else f"{path}: missing or unreadable")
    return raw


def check_tree(root, paths):
    expected_dirs = {
        parent.as_posix() for path in paths for parent in PurePosixPath(path).parents
        if parent != PurePosixPath(".")
    }
    files, dirs = set(), set()

    def on_error(exc):
        raise exc

    for directory, children, names in os.walk(root, followlinks=False, onerror=on_error):
        base = Path(directory).relative_to(root)
        files.update((base / name).as_posix() for name in names)
        dirs.update((base / name).as_posix() for name in children)
    require(files == paths and dirs == expected_dirs, "bundle tree differs from pin file set")


def read_bundle(repo):
    root = repo / BUNDLE
    problems = ec.fixed_tree_root_problems(repo, BUNDLE)
    if not problems:
        ec.bundle_entry_gate(root, "layout-spec handoff", problems)
    require(not problems, "; ".join(problems))
    pin = strict_json(read(root, PIN), PIN)
    exact(pin, "schema producer_repository producer_commit files", PIN)
    require(pin["schema"] == PIN_SCHEMA and pin["producer_repository"] == PRODUCER
            and pin["producer_commit"] == COMMIT, "source pin identity mismatch")
    require(isinstance(pin["files"], list), "source files must be an array")
    descriptors = {}
    for row in pin["files"]:
        exact(row, "path sha256 bytes", "source file")
        path = row["path"]
        require(path in (REGISTRY, MANIFEST) or spec_path(path), "invalid source file path")
        require(path not in descriptors, "duplicate source file path")
        require(matches(SHA256, row["sha256"]) and size(row["bytes"]), "invalid source file pin")
        descriptors[path] = row
    require({REGISTRY, MANIFEST} <= descriptors.keys(), "source pin missing registry or manifest")
    check_tree(root, {PIN, *descriptors})
    files = {}
    for path, row in sorted(descriptors.items()):
        raw = read(root, path)
        require(digest(raw) == row["sha256"] and len(raw) == row["bytes"],
                f"source digest or size mismatch: {path}")
        files[path] = raw
    return files


def registry_entries(raw):
    registry = strict_json(raw, REGISTRY)
    exact(registry, "schema phase entries", "registry")
    require(registry["schema"] == "mumei-demo.schema-registry/v0", "registry schema mismatch")
    require(isinstance(registry["phase"], str) and registry["phase"].strip(), "invalid registry phase")
    require(isinstance(registry["entries"], list) and registry["entries"], "invalid registry entries")
    rows = {}
    for entry in registry["entries"]:
        exact(entry, "id owner layout_spec layout_spec_sha256 status registered_at_commit", "registry entry")
        schema_id = entry["id"]
        require(matches(SCHEMA_ID, schema_id), "invalid registry schema ID")
        require(schema_id not in rows, "duplicate registry schema ID")
        owners = entry["owner"]
        require(isinstance(owners, list) and owners
                and all(ec.strict_relpath(owner) is not None and owner.isprintable() for owner in owners)
                and len(set(owners)) == len(owners), "invalid registry owners")
        require(entry["status"] in ("active", "deprecated", "frozen")
                and matches(SHA1, entry["registered_at_commit"]), "invalid registry metadata")
        path, sha = entry["layout_spec"], entry["layout_spec_sha256"]
        require((path is None and sha is None) or (spec_path(path) and matches(SHA256, sha)),
                "invalid registry layout spec pin")
        rows[schema_id] = (path, sha)
    require(MANIFEST_ID in rows and rows[MANIFEST_ID][0] == SELF_SPEC, "manifest self-binding mismatch")
    return rows


def verify_inventory(files):
    raw_registry = files[REGISTRY]
    registry = registry_entries(raw_registry)
    expected = {path for path, _ in registry.values() if path is not None}
    require(set(files) == {REGISTRY, MANIFEST, *expected}, "source pin spec set differs from registry")

    manifest = strict_json(files[MANIFEST], MANIFEST)
    exact(manifest, "schema registry entries", "manifest")
    require(manifest["schema"] == MANIFEST_ID, "manifest schema mismatch")
    descriptor = manifest["registry"]
    exact(descriptor, "path sha256 bytes", "manifest registry descriptor")
    require(size(descriptor["bytes"]) and descriptor == {
        "path": REGISTRY, "sha256": digest(raw_registry), "bytes": len(raw_registry),
    }, "manifest registry descriptor mismatch")
    require(isinstance(manifest["entries"], list), "invalid manifest entries")
    details = {path: (digest(files[path]), len(files[path])) for path in expected}
    ids = []
    for row in manifest["entries"]:
        exact(row, "schema_id layout_spec layout_spec_sha256 layout_spec_bytes", "manifest entry")
        schema_id = row["schema_id"]
        require(matches(SCHEMA_ID, schema_id) and schema_id in registry, "unexpected manifest schema ID")
        ids.append(schema_id)
        path, sha = registry[schema_id]
        require(row["layout_spec"] == path and row["layout_spec_sha256"] == sha,
                f"manifest entry differs from registry: {schema_id}")
        count = row["layout_spec_bytes"]
        if path is None:
            require(count is None, "unpinned manifest row must be all-null")
        else:
            actual_sha, actual_size = details[path]
            require(sha == actual_sha, f"registry spec digest mismatch: {schema_id}")
            require(size(count) and count == actual_size, f"manifest spec byte count mismatch: {schema_id}")
    require(ids == sorted(registry), "manifest ID set or ordering differs from registry")
    return registry


def verify_binding(repo, registry):
    profile = strict_json(read(repo, PROFILE), PROFILE)
    exact(profile, "schema bindings", "profile")
    require(profile["schema"] == PROFILE_SCHEMA, "compatibility profile schema mismatch")
    bindings = profile["bindings"]
    require(isinstance(bindings, list), "compatibility bindings must be an array")
    if not bindings:
        return []
    reference = alignment.CANONICAL_SPEC_REFERENCE
    require(reference["repository"] == PRODUCER, "semantic-copy consumer reference repository mismatch")
    expected = {
        SEMANTIC_COPY_ID: (VALIDATOR, reference["file"], reference["file_sha256"]),
        **REVIEWED_LAYOUTS,
    }
    seen = set()
    for row in bindings:
        schema_id = row.get("schema_id") if isinstance(row, dict) else None
        require(isinstance(schema_id, str) and schema_id in expected, "unsupported compatibility binding")
        require(schema_id not in seen, "unsupported or duplicate compatibility bindings")
        seen.add(schema_id)
        keys = "schema_id validator layout_spec_sha256"
        if schema_id != SEMANTIC_COPY_ID:
            keys += " enforced_fields unchecked"
        exact(row, keys, "compatibility binding")
        if schema_id != SEMANTIC_COPY_ID:
            for key in ("enforced_fields", "unchecked"):
                notes = row[key]
                require(isinstance(notes, list) and notes
                        and all(isinstance(note, str) and note.strip() for note in notes),
                        f"invalid compatibility scope notes ({key}): {schema_id}")
        validator, path, sha = expected[schema_id]
        require(row["validator"] == validator, f"unsupported compatibility binding validator: {schema_id}")
        require(matches(SHA256, row["layout_spec_sha256"]) and row["layout_spec_sha256"] == sha,
                f"profile digest differs from consumer reference: {schema_id}")
        require(registry.get(schema_id) == (path, sha),
                f"consumer binding lacks a matching pinned layout spec: {schema_id}")
    require(seen == expected.keys(), "compatibility profile missing reviewed bindings")
    return bindings


def validate(repo):
    inventory = None
    bindings = []
    try:
        registry = verify_inventory(read_bundle(Path(repo)))
        pinned = sum(path is not None for path, _ in registry.values())
        inventory = {"schemas": len(registry), "pinned": pinned, "unpinned": len(registry) - pinned}
        bindings = verify_binding(Path(repo), registry)
        outcome = "verified" if bindings else "inconclusive"
        problems = [] if bindings else ["inventory verified but no compatibility binding requested"]
    except (OSError, ValueError) as exc:
        outcome, problems = "not_established", [str(exc)]
    return {"schema": REPORT_SCHEMA, "outcome": outcome, "producer_commit": COMMIT,
            "inventory": inventory, "bindings": bindings, "problems": problems, "boundary": BOUNDARY}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    result = validate(parser.parse_args().repo)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["outcome"] == "verified" else 1


if __name__ == "__main__":
    raise SystemExit(main())
