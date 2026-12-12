#!/usr/bin/env python3
"""Stage 0/1 consumer validation for iteration-2 full measurement replay.

Stage 0 validates whether the bundle and optional replay-sidecar bytes close the
inputs needed for measurement replay. Stage 1 independently reapplies the frozen
classification decision table to report rows and compares the producer-recorded
classifications without treating those labels as external truth.
"""
from __future__ import annotations

import argparse
import json
import stat
import sys
from pathlib import Path

import evidence_containment as ec
import instrumentation_events
import recheck_iteration2_generation_evidence as generation
import recheck_iteration2_v2_evidence as base
import recheck_iteration2_v2_evidence_v1 as measurement

STAGE0_RESULT_SCHEMA = "mumei-audit-consumer-pilot.iteration2-measurement-replay-stage0/v0"
STAGE1_RESULT_SCHEMA = "mumei-audit-consumer-pilot.iteration2-measurement-replay-stage1/v0"
SIDECAR_SCHEMA = "mumei-demo.iteration2-replay-sidecar/v0"
SIDECAR_TOP_KEYS = {
    "schema", "purpose", "boundary", "binding", "executor", "measured_rows", "ports",
    "witness_manifest", "replay_inputs", "invocation_contract", "platform_contract",
    "output_stability_classification", "z3_runtime", "supersedes",
}
BINDING_KEYS = {"target_bundle_tarball_sha256", "frozen_plan_digest", "producer_machinery_revision", "producer_repo"}
PORT_KEYS = {"defect_id", "run", "cohort", "buggy_mm_sha256", "fixed_mm_sha256", "port_path_in_producer_repo", "sidecar_files"}
REPLAY_INPUT_KEYS = {"file", "sha256", "bytes"}
BOUNDARY = (
    "stage 0/1 measurement-replay validation only — mechanical input closure, decision-table reapplication, "
    "digest integrity, coverage exactness, and report transcription consistency; never correctness, adequacy, "
    "approval, verifier correctness, build provenance, live defect detection, resolution, separation, or semantic-equivalence evidence"
)
MISSING_SIDECAR = "sidecar bytes not supplied: byte closure is missing_evidence"
ROUND1_PRE_REFUSAL_PLAN_DIGEST = "7c8a3961eb3a4748761b8cab75a136bb0a93a5a8a9251c2596e8385d26715e27"
ROUND6_CORPUS75_PLAN_DIGEST = "57174202235a0a99b4a65178386f14335b8ac1bc0a94d66066816562a5428b9f"


def compatibility_profile(plan_digest: str | None) -> dict:
    """Explicit versioned aggregation-compatibility profile, keyed by frozen plan digest."""
    if plan_digest == ROUND1_PRE_REFUSAL_PLAN_DIGEST:
        return {
            "name": "iteration2-pre-refusal/v0",
            "plan_digest": plan_digest,
            "generation_refused_accounting": "absent_by_frozen_schema",
            "rule": "reports must omit aggregation.generation_refused; refusal-aware keys in plan are forbidden",
        }
    profile = {
        "name": "iteration2-refusal-aware/v1",
        "plan_digest": plan_digest,
        "generation_refused_accounting": "required_exact_list",
        "rule": "reports must carry exact sorted generation_refused lists under refusal-aware accounting",
    }
    if plan_digest == ROUND6_CORPUS75_PLAN_DIGEST:
        profile["retention_reason_transcription"] = "required_verbatim"
        profile["name"] = "iteration2-refusal-aware/v2"
    if plan_digest in base.ROUND7_LANE_PLAN_DIGESTS:
        profile["retention_reason_transcription"] = "required_verbatim"
        profile["lane"] = base.ROUND7_LANE_PLAN_DIGESTS[plan_digest]
        profile["name"] = "iteration2-refusal-aware/v3-round7-lane"
    return profile


def parse_file(path: Path, label: str, problems: list[str]):
    if not path.is_file():
        problems.append(f"{label}: bytes absent")
        return None
    return base.parse_strict(path.read_bytes(), label, problems)


def guarded_path(root: Path, rel: str, label: str, problems: list[str]) -> Path | None:
    """Pre-read containment closure for evidence bytes at ``root/rel``.

    Zero-byte closure: symlink targets/parents, non-regular files (FIFO,
    socket, device, directory), escaping or non-normalized relative paths are
    rejected before a single byte is read. Absence is NOT reported here —
    callers keep their existing absent/missing semantics. The root itself is
    trusted harness input (operator-supplied); only its contents are treated
    as untrusted vendored evidence. An active attacker racing the check and
    the read inside the same directory is out of scope — consumers read from
    controlled bundle copies.
    """
    closure = ec.pin_read_problems(Path(root), rel)
    if closure:
        problems.extend(f"{label}: {p}" for p in closure)
        return None
    return Path(root) / rel


def parse_guarded(root: Path, rel: str, label: str, problems: list[str]):
    path = guarded_path(root, rel, label, problems)
    if path is None:
        return None
    return parse_file(path, label, problems)


def safe_sidecar_path(root: Path, rel, label: str, problems: list[str]) -> Path | None:
    if not isinstance(rel, str) or ec.strict_relpath(rel) is None:
        problems.append(f"{label}: unsafe relative path")
        return None
    closure = ec.pin_read_problems(root, rel)
    if closure:
        problems.extend(f"{label}: {p}" for p in closure)
        return None
    path = root / rel
    if not path.is_file():
        problems.append(f"{label}: bytes absent")
        return None
    return path


def validate_file_pin(root: Path, obj, label: str, problems: list[str], byte_count_key="byte_count") -> None:
    if not isinstance(obj, dict):
        problems.append(f"{label}: object required")
        return
    path = safe_sidecar_path(root, obj.get("file"), label, problems)
    if not base.valid_sha256(obj.get("sha256")):
        problems.append(f"{label}.sha256: malformed")
    count = obj.get(byte_count_key)
    if not isinstance(count, int) or isinstance(count, bool) or count < 0:
        problems.append(f"{label}.{byte_count_key}: non-negative integer required")
    if path is None:
        return
    data = path.read_bytes()
    if base.valid_sha256(obj.get("sha256")) and base.sha256_bytes(data) != obj["sha256"]:
        problems.append(f"{label}: sha256 mismatch")
    if isinstance(count, int) and not isinstance(count, bool) and len(data) != count:
        problems.append(f"{label}: byte count mismatch")


def baseline_artifact_path(bundle: Path, reference, expected_sha256, plan_digest: str | None, label: str, problems: list[str]) -> Path | None:
    round7_lane = base.ROUND7_LANE_PLAN_DIGESTS.get(plan_digest) if plan_digest else None
    if round7_lane is not None and isinstance(reference, str) and reference == base.ROUND7_BASELINE_BINDING_REFERENCE_PREFIX + str(expected_sha256):
        path = guarded_path(bundle, "iteration1.json", label, problems)
        if path is None:
            return None
        if not path.is_file():
            problems.append(f"{label}: round-7 content-addressed iteration1 bytes absent")
            return None
        return path
    return artifact_path(bundle, reference, label, problems)


def artifact_path(bundle: Path, reference, label: str, problems: list[str]) -> Path | None:
    if not isinstance(reference, str) or not reference.startswith("artifact://"):
        problems.append(f"{label}: artifact:// reference required")
        return None
    rel = reference[len("artifact://"):]
    if ec.strict_relpath(rel) is None:
        problems.append(f"{label}: unsafe artifact reference")
        return None
    closure = ec.pin_read_problems(bundle, rel)
    if closure:
        problems.extend(f"{label}: {p}" for p in closure)
        return None
    path = bundle / rel
    if not path.is_file():
        problems.append(f"{label}: referenced bytes absent")
        return None
    return path


def load_plan(bundle: Path, problems: list[str]):
    plan = parse_guarded(bundle, "plan.json", "plan.json", problems)
    if not isinstance(plan, dict):
        return None, None
    digest = base.plan_digest(plan)
    if plan.get("plan_digest") != digest:
        problems.append("plan.json: embedded plan digest does not recompute")
    return plan, digest


def load_reports(bundle: Path, problems: list[str]):
    reports = []
    rows = []
    for path in sorted(bundle.glob("report.*.json")):
        doc = parse_guarded(bundle, path.name, path.name, problems)
        if not isinstance(doc, dict):
            continue
        reports.append((path.name, doc))
        for index, row in enumerate(doc.get("rows") or []):
            if isinstance(row, dict):
                rows.append((path.name, index, doc.get("cohort"), row))
    return reports, rows


def row_key(row) -> str | None:
    return base.cohort_key(row.get("cohort_key"))


def validate_bundle_inventory(bundle: Path):
    problems: list[str] = []
    inventory: dict = {}
    plan, plan_digest = load_plan(bundle, problems)
    reports, rows = load_reports(bundle, problems)
    keys = [row_key(row) for _rn, _i, _c, row in rows]
    row_keys = sorted(key for key in keys if key)
    inventory["reports"] = len(reports)
    inventory["measured_rows"] = len(rows)
    inventory["distinct_defects"] = len({key.split("/run", 1)[0] for key in row_keys})
    inventory["cohort_rows"] = {name: sum(1 for _rn, _i, cohort, _row in rows if cohort == name) for name in base.COHORT_NAMES}

    if isinstance(plan, dict):
        generation_pins = plan.get("candidate_generation") or {}
        candidate_ref = (generation_pins.get("candidate_bytes") or {}).get("manifest_reference")
        candidate_manifest_path = artifact_path(bundle, candidate_ref, "candidate manifest pin", problems) if candidate_ref else None
        candidate_manifest = parse_file(candidate_manifest_path, "candidate manifest", problems) if candidate_manifest_path else None
        entries = candidate_manifest.get("entries") if isinstance(candidate_manifest, dict) else []
        inventory["candidate_entries"] = len(entries) if isinstance(entries, list) else 0
        inventory["generation_refused_rows"] = len(generation_pins.get("refused_rows") or [])
        for pin_name in ("refusals", "policy_document"):
            pin = generation_pins.get(pin_name) or {}
            path = artifact_path(bundle, pin.get("reference"), f"{pin_name} pin", problems) if pin.get("reference") else None
            if path is not None:
                data = path.read_bytes()
                if pin.get("sha256") != base.sha256_bytes(data):
                    problems.append(f"{pin_name}: pinned sha256 mismatch")
                if pin.get("byte_count") is not None and pin.get("byte_count") != len(data):
                    problems.append(f"{pin_name}: pinned byte_count mismatch")

        binding_refs = set()
        for cohort in (plan.get("cohorts") or {}).values():
            binding = (cohort or {}).get("baseline_labels_binding") or {}
            if binding.get("artifact_reference"):
                binding_refs.add((binding["artifact_reference"], binding.get("sha256")))
        inventory["baseline_binding_references"] = len(binding_refs)
        for reference, expected in sorted(binding_refs):
            path = baseline_artifact_path(bundle, reference, expected, plan_digest, "baseline binding", problems)
            if path is not None and base.sha256_bytes(path.read_bytes()) != expected:
                problems.append("baseline binding: artifact sha256 mismatch")

    evidence_counts = {"vacuity": 0, "retention": 0, "row_evidence": 0}
    transcript_rows = 0
    seen_row_keys = set()
    for report_name, index, cohort, row in rows:
        label = f"{report_name}.rows[{index}]"
        key = row_key(row)
        if key is None:
            problems.append(f"{label}: malformed cohort key")
            continue
        if key in seen_row_keys:
            problems.append(f"{label}: duplicate measured row {key}")
        seen_row_keys.add(key)
        cid, run = row["cohort_key"]["id"], row["cohort_key"]["run"]
        expected_refs = {
            "vacuity": f"artifact://iteration2/vacuity/{cid}/run{run}",
            "retention": f"artifact://iteration2/retention/{cid}/run{run}",
            "row_evidence": f"artifact://iteration2/row-evidence/{cid}/run{run}",
        }
        artifacts = row.get("evidence_artifacts")
        if not isinstance(artifacts, list):
            problems.append(f"{label}.evidence_artifacts: array required")
            continue
        by_ref = {item.get("reference"): item for item in artifacts if isinstance(item, dict)}
        for kind, reference in expected_refs.items():
            item = by_ref.get(reference)
            if item is None:
                problems.append(f"{label}: missing {kind} artifact reference")
                continue
            path = artifact_path(bundle, reference, f"{label}.{kind}", problems)
            if path is None:
                continue
            data = path.read_bytes()
            if item.get("sha256") != base.sha256_bytes(data):
                problems.append(f"{label}.{kind}: artifact sha256 mismatch")
            evidence_counts[kind] += 1
            doc = base.parse_strict(data, f"{label}.{kind}", problems)
            if kind == "row_evidence" and isinstance(doc, dict):
                raw_b = doc.get("buggy_verify_raw")
                raw_f = doc.get("fixed_verify_raw")
                if not isinstance(raw_b, dict) or not isinstance(raw_f, dict):
                    problems.append(f"{label}.row_evidence: raw verifier transcript objects required")
                elif "seconds" in raw_b or "seconds" in raw_f:
                    problems.append(f"{label}.row_evidence: seconds field must be excluded by the row-evidence contract")
                elif not raw_b.get("outcome") or not raw_f.get("outcome"):
                    problems.append(f"{label}.row_evidence: transcript outcomes required")
                else:
                    transcript_rows += 1
        candidate = row.get("candidate_artifact") or {}
        cpath = artifact_path(bundle, candidate.get("reference"), f"{label}.candidate", problems)
        if cpath is not None and candidate.get("sha256") != base.sha256_bytes(cpath.read_bytes()):
            problems.append(f"{label}.candidate: artifact sha256 mismatch")
    inventory["vacuity_artifacts"] = evidence_counts["vacuity"]
    inventory["retention_artifacts"] = evidence_counts["retention"]
    inventory["row_evidence_artifacts"] = evidence_counts["row_evidence"]
    inventory["rows_with_transcripts"] = transcript_rows

    measurement_result, measurement_code = measurement.recheck(bundle)
    generation_result, generation_code = generation.recheck(bundle)
    inventory["measurement_lane_outcome"] = measurement_result.get("outcome")
    inventory["generation_lane_outcome"] = generation_result.get("outcome")
    if measurement_code:
        problems.append("bundle measurement lane is not verified; stage0 closure cannot promote inconsistent evidence")
    if generation_code:
        problems.append("bundle generation lane is not verified; refusal-aware closure cannot promote inconsistent evidence")
    inventory["measured_row_keys"] = row_keys
    return inventory, row_keys, plan_digest, problems


SIDECAR_V0_SCHEMA = "mumei-demo.iteration2-replay-sidecar/v0"
SIDECAR_V0_TOP_KEYS = {"binding", "boundary", "executor", "invocation_contract", "measured_rows", "ports", "purpose", "schema", "z3_runtime"}
PORT_V0_KEYS = {"defect_id", "run", "cohort", "buggy_mm_sha256", "fixed_mm_sha256", "port_path_in_producer_repo", "sidecar_files"}


def validate_sidecar_manifest_shape(manifest, problems: list[str]) -> None:
    if not isinstance(manifest, dict):
        problems.append("sidecar manifest: object required")
        return
    if set(manifest) == SIDECAR_V0_TOP_KEYS:
        binding = manifest.get("binding")
        if not isinstance(binding, dict) or set(binding) != BINDING_KEYS:
            problems.append("sidecar binding: exact keys violation")
        else:
            for key in ("target_bundle_tarball_sha256", "frozen_plan_digest"):
                if not base.valid_sha256(binding[key]):
                    problems.append(f"sidecar binding.{key}: malformed")
            if not isinstance(binding["producer_machinery_revision"], str) or len(binding["producer_machinery_revision"]) != 40:
                problems.append("sidecar binding.producer_machinery_revision: malformed")
            if binding["producer_repo"] != "mumei-lang/mumei-demo":
                problems.append("sidecar binding.producer_repo: unexpected repository")
        if not isinstance(manifest.get("ports"), dict) or not manifest["ports"]:
            problems.append("sidecar ports: non-empty object required")
        return
    if set(manifest) != SIDECAR_TOP_KEYS:
        problems.append(f"sidecar manifest: exact keys violation missing={sorted(SIDECAR_TOP_KEYS-set(manifest))} extra={sorted(set(manifest)-SIDECAR_TOP_KEYS)}")
        return
    if manifest["schema"] != SIDECAR_SCHEMA:
        problems.append("sidecar manifest.schema: unknown schema")
    binding = manifest.get("binding")
    if not isinstance(binding, dict) or set(binding) != BINDING_KEYS:
        problems.append("sidecar binding: exact keys violation")
    else:
        for key in ("target_bundle_tarball_sha256", "frozen_plan_digest"):
            if not base.valid_sha256(binding[key]):
                problems.append(f"sidecar binding.{key}: malformed")
        if not isinstance(binding["producer_machinery_revision"], str) or len(binding["producer_machinery_revision"]) != 40:
            problems.append("sidecar binding.producer_machinery_revision: malformed")
        if binding["producer_repo"] != "mumei-lang/mumei-demo":
            problems.append("sidecar binding.producer_repo: unexpected repository")
    if not isinstance(manifest.get("ports"), dict) or not manifest["ports"]:
        problems.append("sidecar ports: non-empty object required")
    if not isinstance(manifest.get("replay_inputs"), dict) or not manifest["replay_inputs"]:
        problems.append("sidecar replay_inputs: non-empty object required")


def validate_sidecar_bytes(sidecar_root: Path, manifest, row_keys: list[str], plan_digest: str | None, bundle: Path, problems: list[str]) -> dict:
    inventory: dict = {"byte_closure": "not_checked"}
    if not isinstance(manifest, dict):
        return inventory
    if set(manifest) == SIDECAR_V0_TOP_KEYS:
        return validate_sidecar_bytes_v0(sidecar_root, manifest, row_keys, plan_digest, bundle, problems)
    if manifest.get("measured_rows") != len(row_keys):
        problems.append("sidecar measured_rows does not match measured report rows")
    binding = manifest.get("binding") or {}
    if plan_digest and binding.get("frozen_plan_digest") != plan_digest:
        problems.append("sidecar binding frozen plan digest mismatch")
    digests_path = guarded_path(bundle, "consumer_verification/digests.json", "consumer verification digests", problems)
    if digests_path is not None and digests_path.is_file():
        digests = parse_file(digests_path, "consumer verification digests", problems)
        if isinstance(digests, dict) and binding.get("target_bundle_tarball_sha256") != digests.get("source_tarball_sha256"):
            problems.append("sidecar binding target bundle tarball digest mismatch")

    executor = manifest.get("executor")
    if not isinstance(executor, dict):
        problems.append("sidecar executor: object required")
    else:
        validate_file_pin(sidecar_root, executor, "sidecar executor", problems)
        path = safe_sidecar_path(sidecar_root, executor.get("file"), "sidecar executor", problems)
        if path is not None and not (path.stat().st_mode & stat.S_IXUSR):
            problems.append("sidecar executor: executable bit absent")
    runtime = manifest.get("z3_runtime")
    if not isinstance(runtime, dict):
        problems.append("sidecar z3_runtime: object required")
    else:
        validate_file_pin(sidecar_root, runtime, "sidecar z3 runtime", problems)
    witness_manifest = manifest.get("witness_manifest")
    if not isinstance(witness_manifest, dict):
        problems.append("sidecar witness_manifest: object required")
    else:
        validate_file_pin(sidecar_root, witness_manifest, "sidecar witness manifest", problems)

    ports = manifest.get("ports") if isinstance(manifest.get("ports"), dict) else {}
    port_keys = sorted(ports)
    expected = sorted(row_keys)
    if port_keys != expected:
        problems.append(f"sidecar ports coverage mismatch missing={sorted(set(expected)-set(port_keys))} extra={sorted(set(port_keys)-set(expected))}")
    source_mismatches = []
    for key in sorted(set(expected) & set(port_keys)):
        entry = ports[key]
        label = f"sidecar ports[{key}]"
        if not isinstance(entry, dict) or set(entry) != PORT_KEYS:
            problems.append(f"{label}: exact keys violation")
            continue
        cid, run_text = key.split("/run", 1)
        try:
            run_number = int(run_text)
        except ValueError:
            run_number = -1
        if entry["defect_id"] != cid or entry["run"] != run_number:
            problems.append(f"{label}: key/defect/run mismatch")
        files = entry.get("sidecar_files")
        if not isinstance(files, dict):
            problems.append(f"{label}.sidecar_files: object required")
            continue
        for variant in ("buggy", "fixed"):
            expected_sha = entry.get(f"{variant}_mm_sha256")
            if not base.valid_sha256(expected_sha):
                problems.append(f"{label}.{variant}: malformed sha256 pin")
            path = safe_sidecar_path(sidecar_root, files.get(variant), f"{label}.{variant}", problems)
            if path is not None and base.sha256_bytes(path.read_bytes()) != expected_sha:
                problems.append(f"{label}.{variant}: sha256 mismatch")
        row_rel = f"iteration2/row-evidence/{cid}/run{run_text}"
        row_evidence = guarded_path(bundle, row_rel, f"row evidence {key}", problems)
        if row_evidence is not None and row_evidence.is_file():
            doc = base.parse_strict(row_evidence.read_bytes(), f"row evidence {key}", problems)
            if isinstance(doc, dict) and (doc.get("source_buggy_mm_sha256") != entry["buggy_mm_sha256"] or doc.get("source_fixed_mm_sha256") != entry["fixed_mm_sha256"]):
                source_mismatches.append(key)
    if source_mismatches:
        problems.append(f"sidecar port digests diverge from row evidence source pins: {source_mismatches}")

    defects = sorted({key.split("/run", 1)[0] for key in row_keys})
    replay_inputs = manifest.get("replay_inputs") if isinstance(manifest.get("replay_inputs"), dict) else {}
    input_defects = sorted(replay_inputs)
    if input_defects != defects:
        problems.append(f"sidecar replay input coverage mismatch missing={sorted(set(defects)-set(input_defects))} extra={sorted(set(input_defects)-set(defects))}")
    for defect in sorted(set(defects) & set(input_defects)):
        entry = replay_inputs[defect]
        if not isinstance(entry, dict) or set(entry) != REPLAY_INPUT_KEYS:
            problems.append(f"sidecar replay_inputs[{defect}]: exact keys violation")
            continue
        validate_file_pin(sidecar_root, entry, f"sidecar replay_inputs[{defect}]", problems, byte_count_key="bytes")

    invocation = manifest.get("invocation_contract")
    if not isinstance(invocation, dict):
        problems.append("sidecar invocation contract: object required")
    else:
        if invocation.get("argv") != ["mumei", "verify", "--json", "case.mm"]:
            problems.append("sidecar invocation argv exact contract mismatch")
        if invocation.get("timeout_seconds") != 120:
            problems.append("sidecar invocation timeout mismatch")
        loader = invocation.get("loader_environment")
        if not isinstance(loader, str) or "LD_LIBRARY_PATH" not in loader or "libz3.so.4" not in loader:
            problems.append("sidecar loader environment does not close pinned libz3 resolution")
    output = manifest.get("output_stability_classification")
    if not isinstance(output, dict) or output.get("classification") != "producer_declared_deterministic":
        problems.append("sidecar output stability classification must remain producer_declared_deterministic")
    inventory.update({
        "byte_closure": "checked",
        "executor_sha256": (executor or {}).get("sha256") if isinstance(executor, dict) else None,
        "z3_runtime_sha256": (runtime or {}).get("sha256") if isinstance(runtime, dict) else None,
        "port_rows": len(port_keys),
        "witness_replay_inputs": len(input_defects),
    })
    return inventory




def validate_sidecar_bytes_v0(sidecar_root: Path, manifest, row_keys: list[str], plan_digest: str | None, bundle: Path, problems: list[str]) -> dict:
    """Round-4 one-shot packager format (mumei-demo.iteration2-replay-sidecar/v0).

    Strictness preserved from the legacy validator: binding verification, byte closure,
    port coverage, argv/env contract. v0 semantics differences, all verified mechanically:
    - measured_rows counts covered rows including exactly the generation-refused rows
      (refusal-annotated superset coverage, never silent skipping)
    - binding.frozen_plan_digest pins the plan.json artifact byte sha256 (the canonical
      plan digest binding is supplied transitively by target_bundle_tarball_sha256)
    - ports include generation-refused rows with explicit absence annotation
    """
    inventory: dict = {"byte_closure": "not_checked", "sidecar_format": "v0"}
    generation_refused = set()
    plan = load_plan(bundle, problems)[0]
    if isinstance(plan, dict):
        generation_refused = set((plan.get("candidate_generation") or {}).get("refused_rows") or [])

    binding = manifest.get("binding") or {}
    plan_path = guarded_path(bundle, "plan.json", "plan.json bytes", problems)
    plan_file = parse_file(plan_path, "plan.json bytes", problems) if plan_path is not None else None
    plan_bytes = plan_path.read_bytes() if plan_path is not None and plan_path.is_file() else None
    if plan_bytes is not None and binding.get("frozen_plan_digest") != base.sha256_bytes(plan_bytes):
        problems.append("sidecar binding frozen plan digest mismatch")
    digests_path = guarded_path(bundle, "consumer_verification/digests.json", "consumer verification digests", problems)
    if digests_path is not None and digests_path.is_file():
        digests = parse_file(digests_path, "consumer verification digests", problems)
        if isinstance(digests, dict) and binding.get("target_bundle_tarball_sha256") != digests.get("source_tarball_sha256"):
            problems.append("sidecar binding target bundle tarball digest mismatch")

    executor = manifest.get("executor")
    if not isinstance(executor, dict):
        problems.append("sidecar executor: object required")
    else:
        validate_file_pin(sidecar_root, executor, "sidecar executor", problems)
        path = safe_sidecar_path(sidecar_root, executor.get("file"), "sidecar executor", problems)
        if path is not None and not (path.stat().st_mode & stat.S_IXUSR):
            problems.append("sidecar executor: executable bit absent")

    runtime = manifest.get("z3_runtime")
    if not isinstance(runtime, dict):
        problems.append("sidecar z3_runtime: object required")
    else:
        files = runtime.get("files")
        if not isinstance(files, dict) or not files:
            problems.append("sidecar z3_runtime.files: non-empty object required")
        else:
            for name in sorted(files):
                entry = files[name]
                if not isinstance(entry, dict) or set(entry) != {"bytes", "sha256"}:
                    problems.append(f"sidecar z3_runtime.files[{name}]: exact keys violation")
                    continue
                rel = (runtime.get("directory") or "") + "/" + name
                path = safe_sidecar_path(sidecar_root, rel, f"sidecar z3_runtime {name}", problems)
                if path is not None:
                    data = path.read_bytes()
                    if base.sha256_bytes(data) != entry["sha256"]:
                        problems.append(f"sidecar z3_runtime {name}: sha256 mismatch")
                    if len(data) != entry["bytes"]:
                        problems.append(f"sidecar z3_runtime {name}: byte count mismatch")

    ports = manifest.get("ports") if isinstance(manifest.get("ports"), dict) else {}
    port_keys = sorted(ports)
    expected_measured = sorted(row_keys)
    measured_in_ports = sorted(k for k in port_keys if k in set(expected_measured))
    if measured_in_ports != expected_measured:
        problems.append(f"sidecar ports coverage mismatch missing={sorted(set(expected_measured)-set(measured_in_ports))}")
    refused_in_ports = sorted(k for k in port_keys if k not in set(expected_measured))
    if sorted(refused_in_ports) != sorted(generation_refused):
        problems.append(f"sidecar ports extra rows are not exactly the generation-refused rows: extra={refused_in_ports} refused={sorted(generation_refused)}")
    if manifest.get("measured_rows") != len(port_keys):
        problems.append("sidecar measured_rows does not match covered port rows")

    source_mismatches = []
    witnessed_rows = 0
    for key in port_keys:
        entry = ports[key]
        label = f"sidecar ports[{key}]"
        if not isinstance(entry, dict) or not PORT_V0_KEYS <= set(entry):
            problems.append(f"{label}: required keys violation")
            continue
        allowed_extra = {"vacuity_control_witness_raw_values", "vacuity_control_witness_sha256", "vacuity_witness_absent_reason"}
        if set(entry) - PORT_V0_KEYS - allowed_extra:
            problems.append(f"{label}: unexpected keys {sorted(set(entry)-PORT_V0_KEYS-allowed_extra)}")
            continue
        cid, run_text = key.split("/run", 1)
        try:
            run_number = int(run_text)
        except ValueError:
            run_number = -1
        if entry["defect_id"] != cid or entry["run"] != run_number:
            problems.append(f"{label}: key/defect/run mismatch")
        files = entry.get("sidecar_files")
        if not isinstance(files, dict):
            problems.append(f"{label}.sidecar_files: object required")
            continue
        for variant in ("buggy", "fixed"):
            expected_sha = entry.get(f"{variant}_mm_sha256")
            if not base.valid_sha256(expected_sha):
                problems.append(f"{label}.{variant}: malformed sha256 pin")
            path = safe_sidecar_path(sidecar_root, files.get(variant), f"{label}.{variant}", problems)
            if path is not None and base.sha256_bytes(path.read_bytes()) != expected_sha:
                problems.append(f"{label}.{variant}: sha256 mismatch")
        if entry.get("vacuity_witness_absent_reason"):
            pass
        elif key in generation_refused:
            problems.append(f"{label}: generation-refused row requires explicit witness absence annotation")
        else:
            witness_path = safe_sidecar_path(sidecar_root, files.get("vacuity_witness"), f"{label}.vacuity_witness", problems)
            if witness_path is not None:
                data = witness_path.read_bytes()
                doc = base.parse_strict(data, f"{label}.vacuity_witness", problems)
                if isinstance(doc, dict) and not isinstance(doc.get("witness_raw_values"), dict):
                    # canonical intent: conditional — required only when witness extraction succeeded
                    if not (doc.get("verdict") == "not_established" and isinstance(doc.get("reason"), str) and doc.get("reason")):
                        problems.append(f"{label}.vacuity_witness: witness_raw_values object required unless verdict is not_established with a verbatim reason")
                # pin semantics (producer-declared, consumer-verified formula): sha256 of
                # json.dumps(witness_raw_values, sort_keys=True) with Python default separators.
                # implementation-dependent canonicalization — round-4 report registers the design gap.
                if isinstance(doc, dict) and isinstance(doc.get("witness_raw_values"), dict):
                    recomputed = base.sha256_bytes(json.dumps(doc["witness_raw_values"], sort_keys=True).encode())
                    if not base.valid_sha256(entry.get("vacuity_control_witness_sha256")):
                        problems.append(f"{label}.vacuity_witness: malformed sha256 pin")
                    elif recomputed != entry["vacuity_control_witness_sha256"]:
                        problems.append(f"{label}.vacuity_witness: sha256 pin does not recompute from witness raw values")
                    elif entry.get("vacuity_control_witness_raw_values") != doc["witness_raw_values"]:
                        problems.append(f"{label}.vacuity_witness: embedded raw values diverge from sidecar file")
                    else:
                        witnessed_rows += 1
            vacuity_rel = f"iteration2/vacuity/{cid}/run{run_text}"
            bundle_vacuity = guarded_path(bundle, vacuity_rel, f"bundle vacuity {key}", problems)
            if witness_path is not None and bundle_vacuity is not None and bundle_vacuity.is_file():
                bundle_doc = base.parse_strict(bundle_vacuity.read_bytes(), f"bundle vacuity {key}", problems)
                sidecar_doc = base.parse_strict(witness_path.read_bytes(), f"sidecar vacuity {key}", problems)
                if isinstance(bundle_doc, dict) and isinstance(sidecar_doc, dict):
                    if bundle_doc.get("witness_raw_values") != sidecar_doc.get("witness_raw_values"):
                        problems.append(f"{label}: sidecar witness raw values diverge from bundle vacuity artifact")
        row_rel = f"iteration2/row-evidence/{cid}/run{run_text}"
        row_evidence = guarded_path(bundle, row_rel, f"row evidence {key}", problems)
        if row_evidence is not None and row_evidence.is_file():
            doc = base.parse_strict(row_evidence.read_bytes(), f"row evidence {key}", problems)
            if isinstance(doc, dict) and (doc.get("source_buggy_mm_sha256") != entry["buggy_mm_sha256"] or doc.get("source_fixed_mm_sha256") != entry["fixed_mm_sha256"]):
                source_mismatches.append(key)
    if source_mismatches:
        problems.append(f"sidecar port digests diverge from row evidence source pins: {source_mismatches}")

    invocation = manifest.get("invocation_contract")
    if not isinstance(invocation, dict):
        problems.append("sidecar invocation contract: object required")
    else:
        argv = invocation.get("argv")
        if not isinstance(argv, list) or argv[1:] != ["verify", "--json", "case.mm"]:
            problems.append("sidecar invocation argv exact contract mismatch")
        loader = invocation.get("loader_environment")
        ld = (loader or {}).get("LD_LIBRARY_PATH") if isinstance(loader, dict) else loader
        if not isinstance(ld, str) or "z3-runtime" not in ld:
            problems.append("sidecar loader environment does not close pinned libz3 resolution")

    inventory.update({
        "byte_closure": "checked",
        "executor_sha256": (executor or {}).get("sha256") if isinstance(executor, dict) else None,
        "port_rows": len(port_keys),
        "witnessed_rows": witnessed_rows,
        "refused_annotated_rows": len(refused_in_ports),
    })
    return inventory

def validate_stage0(bundle: Path, sidecar_root: Path | None = None):
    bundle = bundle.resolve()
    bundle_inventory, row_keys, plan_digest, bundle_problems = validate_bundle_inventory(bundle)
    sidecar_problems: list[str] = []
    sidecar_inventory: dict = {"byte_closure": "missing_evidence"}
    manifest_root = sidecar_root if sidecar_root is not None else bundle
    manifest_rel = "sidecar_manifest.json" if sidecar_root is not None else "consumer_verification/replay-sidecar-v2-manifest.json"
    manifest_guarded = guarded_path(manifest_root, manifest_rel, "sidecar manifest", sidecar_problems)
    manifest = parse_file(manifest_guarded, "sidecar manifest", sidecar_problems) if manifest_guarded is not None and manifest_guarded.is_file() else None
    if manifest_guarded is None or not manifest_guarded.is_file():
        sidecar_problems.append("sidecar manifest bytes absent")
    validate_sidecar_manifest_shape(manifest, sidecar_problems)
    if sidecar_root is None:
        sidecar_problems.append(MISSING_SIDECAR)
    elif isinstance(manifest, dict):
        sidecar_inventory = validate_sidecar_bytes(sidecar_root.resolve(), manifest, row_keys, plan_digest, bundle, sidecar_problems)
    bundle_outcome = "verified" if not bundle_problems else "not_established"
    sidecar_outcome = "verified" if not sidecar_problems else "not_established"
    problems = [f"bundle: {p}" for p in bundle_problems] + [f"sidecar: {p}" for p in sidecar_problems]
    scope = [
        "round-3 bundle file/digest/schema/refusal-aware inventory closure",
        "measured-row intermediate artifact and transcript closure",
        "replay-sidecar manifest binding and measured-row coverage closure",
        "optional sidecar byte digest/byte-count/executable/runtime closure",
    ]
    result = {
        "schema": STAGE0_RESULT_SCHEMA,
        "outcome": "verified" if not problems else "not_established",
        "boundary": BOUNDARY,
        "bundle_closure": {"outcome": bundle_outcome, "problems": bundle_problems},
        "sidecar_closure": {"outcome": sidecar_outcome, "problems": sidecar_problems},
        "inventory": {k: v for k, v in bundle_inventory.items() if k != "measured_row_keys"},
        "sidecar_inventory": sidecar_inventory,
        "rows_measured": len(row_keys),
        "consumer_verified": scope if not problems else [],
        "consumer_verification_scope": scope,
        "producer_declared_not_consumer_verified": [
            "executor build provenance and binary safety",
            "producer output-stability classification",
            "measurement correctness/adequacy/approval/detection/resolution/separation/semantic equivalence",
        ],
        "problems": problems,
    }
    return result, 0 if not problems else 1


def transcript_position(raw: dict) -> tuple[str | None, str | None]:
    """Consumer reimplementation of the measurement transcript extraction rule."""
    if raw.get("failure_kind") in ("environment_failure", "budget_exhausted"):
        return "unknown", f"verifier operational failure: {raw.get('status')}"
    outcome = raw.get("outcome")
    return outcome if isinstance(outcome, str) else None, None


def load_intermediate_docs(bundle: Path, row: dict, label: str, problems: list[str]):
    """Resolve digest-pinned vacuity/retention/row-evidence artifacts for one row."""
    cid, run = row["cohort_key"]["id"], row["cohort_key"]["run"]
    expected = {
        "vacuity": f"artifact://iteration2/vacuity/{cid}/run{run}",
        "retention": f"artifact://iteration2/retention/{cid}/run{run}",
        "row_evidence": f"artifact://iteration2/row-evidence/{cid}/run{run}",
    }
    artifacts = row.get("evidence_artifacts")
    if not isinstance(artifacts, list):
        problems.append(f"{label}.evidence_artifacts: array required")
        return None
    by_ref = {item.get("reference"): item for item in artifacts if isinstance(item, dict)}
    docs = {}
    for kind, reference in expected.items():
        item = by_ref.get(reference)
        if item is None:
            problems.append(f"{label}: missing {kind} artifact reference")
            return None
        path = artifact_path(bundle, reference, f"{label}.{kind}", problems)
        if path is None:
            return None
        data = path.read_bytes()
        digest = base.sha256_bytes(data)
        if item.get("sha256") != digest:
            problems.append(f"{label}.{kind}: evidence artifact digest mismatch")
        doc = base.parse_strict(data, f"{label}.{kind}", problems)
        if not isinstance(doc, dict):
            return None
        docs[kind] = (doc, digest)
    vacuity_doc, _vd = docs["vacuity"]
    retention_doc, _rd = docs["retention"]
    row_doc, _ed = docs["row_evidence"]
    if vacuity_doc.get("schema") not in base.REPLAY_WITNESS_SCHEMAS:
        problems.append(f"{label}.vacuity: unexpected artifact schema")
    if vacuity_doc.get("schema") == base.REPLAY_WITNESS_SCHEMA_V1 and not isinstance(vacuity_doc.get("witness_raw_values"), dict):
        if not (vacuity_doc.get("verdict") == "not_established" and isinstance(vacuity_doc.get("reason"), str) and vacuity_doc.get("reason")):
            problems.append(f"{label}.vacuity: v1 schema requires witness_raw_values object unless verdict is not_established with a verbatim reason")
    if retention_doc.get("schema") != base.RETENTION_SCHEMA:
        problems.append(f"{label}.retention: unexpected artifact schema")
    if row_doc.get("schema") != "mumei-demo.iteration2-row-evidence/v0":
        problems.append(f"{label}.row_evidence: unexpected artifact schema")
    if row_doc.get("cohort_key") != row.get("cohort_key"):
        problems.append(f"{label}.row_evidence: cohort key mismatch")
    if not isinstance(row_doc.get("buggy_verify_raw"), dict) or not isinstance(row_doc.get("fixed_verify_raw"), dict):
        problems.append(f"{label}.row_evidence: raw transcript objects required")
        return None
    return docs


def validate_row_shape(row: dict, label: str, problems: list[str]) -> bool:
    if set(row) != base.REPORT_ROW_KEYS:
        problems.append(f"{label}: exact row keys violation")
        return False
    if row_key(row) is None:
        problems.append(f"{label}: malformed cohort key")
        return False
    ref = row.get("baseline_label_reference")
    if not isinstance(ref, dict) or not isinstance(ref.get("is_false_acceptance"), bool) or not isinstance(ref.get("is_correct_behavior"), bool):
        problems.append(f"{label}.baseline_label_reference: verbatim booleans required")
        return False
    if row.get("post_replacement_buggy_outcome") not in base.POST_OUTCOMES or row.get("post_replacement_fixed_outcome") not in base.POST_OUTCOMES:
        problems.append(f"{label}: unknown post-replacement outcome vocabulary")
        return False
    vacuity = row.get("vacuity_control_evidence")
    if not isinstance(vacuity, dict) or vacuity.get("verdict") not in base.VACUITY_VOCABULARY:
        problems.append(f"{label}.vacuity_control_evidence: unknown verdict vocabulary")
        return False
    if row.get("classification") not in base.ALLOWED_CLASSIFICATIONS:
        problems.append(f"{label}.classification: undefined classification")
        return False
    return True


def replay_stage1(bundle: Path):
    problems: list[str] = []
    plan, digest = load_plan(bundle, problems)
    reports, rows = load_reports(bundle, problems)
    table = ((plan or {}).get("classification") or {}).get("decision_table") if isinstance(plan, dict) else None
    base.validate_decision_table(table, problems)
    row_results = []
    mismatches = []
    seen = set()
    if isinstance(table, list):
        for report_name, index, cohort, row in rows:
            label = f"{report_name}.rows[{index}]"
            if not validate_row_shape(row, label, problems):
                continue
            key = row_key(row)
            if key in seen:
                problems.append(f"{label}: duplicate measured row {key}")
            seen.add(key)
            if isinstance(plan, dict) and row.get("baseline_label_reference"):
                cohort_plan = ((plan.get("cohorts") or {}).get(cohort) or {})
                frozen = (cohort_plan.get("baseline_labels") or {}).get(key) or {}
                recorded = row["baseline_label_reference"]
                for field in ("buggy_outcome", "fixed_outcome", "is_false_acceptance", "is_correct_behavior"):
                    if recorded.get(field) != frozen.get(field):
                        problems.append(f"{label}: baseline label {field} diverges from frozen plan label")
                row = dict(row)
                row["baseline_label_reference"] = dict(recorded)
            docs = load_intermediate_docs(bundle, row, label, problems)
            if docs is None:
                continue
            vacuity_doc, vacuity_digest = docs["vacuity"]
            retention_doc, retention_digest = docs["retention"]
            row_doc, _row_digest = docs["row_evidence"]

            post_buggy, buggy_failure = transcript_position(row_doc["buggy_verify_raw"])
            post_fixed, fixed_failure = transcript_position(row_doc["fixed_verify_raw"])
            operational_failure = None
            if buggy_failure is not None:
                operational_failure = f"buggy {buggy_failure}"
            elif fixed_failure is not None:
                operational_failure = f"fixed {fixed_failure}"
            if post_buggy not in base.POST_OUTCOMES or post_fixed not in base.POST_OUTCOMES:
                problems.append(f"{label}: transcript extraction produced unknown outcome vocabulary")
                continue
            if row.get("post_replacement_buggy_outcome") != post_buggy or row.get("post_replacement_fixed_outcome") != post_fixed:
                problems.append(f"{label}: report post-replacement outcomes diverge from row-evidence transcripts")
            if row.get("operational_failure") != operational_failure:
                problems.append(f"{label}: report operational_failure diverges from row-evidence transcripts")

            vacuity_summary = row.get("vacuity_control_evidence") or {}
            if vacuity_summary.get("verdict") != vacuity_doc.get("verdict"):
                problems.append(f"{label}: report vacuity verdict diverges from vacuity artifact")
            if vacuity_summary.get("artifact_schema") != vacuity_doc.get("schema") or vacuity_summary.get("artifact_digest") != vacuity_digest:
                problems.append(f"{label}: report vacuity artifact binding diverges from artifact bytes")
            retention_summary = row.get("baseline_witness_retention") or {}
            if retention_summary.get("verdict") != retention_doc.get("verdict"):
                problems.append(f"{label}: report retention verdict diverges from retention artifact")
            if retention_summary.get("artifact_schema") != retention_doc.get("schema") or retention_summary.get("artifact_digest") != retention_digest:
                problems.append(f"{label}: report retention artifact binding diverges from artifact bytes")
            if retention_summary.get("witness_provenance_classification") != retention_doc.get("witness_provenance_classification"):
                problems.append(f"{label}: report witness provenance diverges from retention artifact")

            decision_row = dict(row)
            decision_row["post_replacement_buggy_outcome"] = post_buggy
            decision_row["post_replacement_fixed_outcome"] = post_fixed
            decision_row["operational_failure"] = operational_failure
            decision_row["vacuity_control_evidence"] = dict(vacuity_summary)
            decision_row["vacuity_control_evidence"]["verdict"] = vacuity_doc.get("verdict")
            reapplied = base.reapply_classification(table, decision_row)
            matched = reapplied is not None and row.get("classification") == reapplied
            if not matched:
                mismatches.append(key)
            row_results.append({"cohort": cohort, "id": row["cohort_key"]["id"], "run": row["cohort_key"]["run"], "classification_match": matched})
    if isinstance(plan, dict):
        plan_keys = set()
        refused = set((plan.get("candidate_generation") or {}).get("refused_rows") or [])
        for cohort_doc in (plan.get("cohorts") or {}).values():
            for item in (cohort_doc or {}).get("keys") or []:
                key = base.cohort_key(item)
                if key and key not in refused:
                    plan_keys.add(key)
        if seen != plan_keys:
            problems.append(f"measured row coverage mismatch missing={sorted(plan_keys-seen)} extra={sorted(seen-plan_keys)} under the selected compatibility profile")
        profile = compatibility_profile(digest)
        pre_refusal = profile["name"] == "iteration2-pre-refusal/v0"
        plan_generation = plan.get("candidate_generation") or {}
        if pre_refusal and (plan_generation.get("refusals") is not None or plan_generation.get("refused_rows") is not None):
            problems.append("pre-refusal compatibility profile violated: plan carries refusal-aware keys")
        for report_name, doc in reports:
            cohort = doc.get("cohort")
            cohort_rows = [row for rn, _i, c, row in rows if rn == report_name and c == cohort]
            aggregation = doc.get("aggregation") or {}
            if aggregation.get("rows_measured") != len(cohort_rows):
                problems.append(f"{report_name}: aggregation.rows_measured mismatch")
            if aggregation.get("distinct_defects") != len({row['cohort_key']['id'] for row in cohort_rows}):
                problems.append(f"{report_name}: aggregation.distinct_defects mismatch")
            cohort_plan_keys = {base.cohort_key(item) for item in (((plan.get('cohorts') or {}).get(cohort) or {}).get('keys') or []) if base.cohort_key(item)}
            expected_refused = sorted(refused & cohort_plan_keys)
            if pre_refusal:
                if "generation_refused" in aggregation:
                    problems.append(f"{report_name}: aggregation.generation_refused must be absent under the pinned pre-refusal profile")
            elif aggregation.get("generation_refused") != expected_refused:
                problems.append(f"{report_name}: aggregation.generation_refused mismatch")
    if mismatches:
        problems.append(f"classification reapplication mismatches: {len(mismatches)} row(s) — classification values redacted")
    scope = [
        "frozen decision-table schema/oracle validation",
        "verbatim frozen baseline-label binding",
        "row-evidence transcript and evaluator-artifact extraction consistency",
        "independent per-row classification reapplication",
        "refusal-aware measured-row coverage and cohort aggregation recomputation",
    ]
    profile = compatibility_profile(digest)
    if profile["name"] == "iteration2-pre-refusal/v0":
        scope[-1] = "pre-refusal measured-row coverage and cohort aggregation recomputation under explicit pinned compatibility profile"
    result = {
        "schema": STAGE1_RESULT_SCHEMA,
        "outcome": "verified" if not problems else "not_established",
        "boundary": BOUNDARY,
        "evaluation_plan_digest": digest,
        "compatibility_profile": profile,
        "rows_reapplied": len(row_results),
        "rows_matched": sum(1 for row in row_results if row["classification_match"]),
        "rows_mismatched": len(mismatches),
        "mismatched_row_keys_redacted": len(mismatches),
        "row_results": row_results,
        "classification_values_redacted": True,
        "consumer_verified": scope if not problems else [],
        "consumer_verification_scope": scope,
        "producer_declared_not_consumer_verified": [
            "whether evaluator artifacts were correctly generated",
            "whether transcripts are correct verifier outputs",
            "correctness/adequacy/approval/detection/resolution/separation/semantic equivalence",
        ],
        "problems": problems,
    }
    return result, 0 if not problems else 1


def emit(result, output: Path | None) -> None:
    text = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if output is None:
        print(text, end="")
    else:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    s0 = sub.add_parser("stage0")
    s0.add_argument("--bundle", type=Path, required=True)
    s0.add_argument("--sidecar-root", type=Path)
    s0.add_argument("--output", type=Path)
    s0.add_argument("--events", type=Path)
    s1 = sub.add_parser("stage1")
    s1.add_argument("--bundle", type=Path, required=True)
    s1.add_argument("--output", type=Path)
    s1.add_argument("--events", type=Path)
    args = parser.parse_args()
    if getattr(args, "events", None) is not None:
        instrumentation_events.append_event(args.events, instrumentation_events.event("consumer re-check", "started", row_key=f"{args.command}:measurement-replay"))
    if args.command == "stage0":
        result, code = validate_stage0(args.bundle, args.sidecar_root)
    else:
        result, code = replay_stage1(args.bundle)
    if getattr(args, "events", None) is not None:
        instrumentation_events.append_event(args.events, instrumentation_events.event("consumer re-check", result.get("outcome", "failed"), row_key=f"{args.command}:measurement-replay", friction=["duration precision limited to event capture times"]))
    emit(result, args.output)
    return code


if __name__ == "__main__":
    sys.exit(main())
