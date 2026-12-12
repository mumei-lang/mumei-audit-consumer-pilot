#!/usr/bin/env python3
"""Independent consumer re-check of iteration-2 v2 evidence bundles.

The consumer never imports or executes producer code. It re-implements the
schema, digest, cohort, classification, baseline-binding, vocabulary, and
artifact-byte checks in Python. The committed bundle is explicitly synthetic:
it validates machinery only and is never real candidate, cohort, defect,
resolution, correctness, adequacy, approval, or semantic-equivalence evidence.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import evidence_containment
import iteration2_producer_compatibility as producer_compat

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BUNDLE = ROOT / "evidence" / "iteration2-v2-synthetic"

RESULT_SCHEMA = "mumei-audit-consumer-pilot.iteration2-v2-evidence-recheck/v0"
BUNDLE_SCHEMA = "mumei-audit-consumer-pilot.iteration2-v2-evidence-bundle/v0"
SUPPORTED_BUNDLE_SCHEMAS = {BUNDLE_SCHEMA, producer_compat.ITERATION2_V2_BUNDLE_SCHEMA}
ROUND7_LANE_PLAN_DIGESTS = {
    "9607b3150b03a51f6f06fa3ab3a626416bd1f4a7fe7c8fae27be250a9f4a4de3": "protection",
    "0aab739a8e56f20e65fb3f0c0bbc36a2f1f8d6449ea633126d9fd21ec7db7965": "naturalistic",
}
ROUND7_BASELINE_BINDING_REFERENCE_PREFIX = "round7-freeze-input-sha256:"
PLAN_SCHEMA = "mumei-demo.iteration2-evaluation-plan/v2"
REPORT_SCHEMA = "mumei-demo.iteration2-measurement-report/v1"
CLASSIFICATION_SCHEMA = "mumei-demo.iteration2-classification/v2"
REPLAY_WITNESS_SCHEMA = "mumei-demo.replay-witness-evaluation/v0"
# Pre-registered round-4 packaging evolution (mumei-demo#671 commitment): witness raw values
# are bundled so consumers can independently recompute replay consistency. v1 acceptance is
# conditional on the raw-values payload being present — never a loosening of v0 strictness.
REPLAY_WITNESS_SCHEMA_V1 = "mumei-demo.replay-witness-evaluation/v1"
REPLAY_WITNESS_SCHEMAS = (REPLAY_WITNESS_SCHEMA, REPLAY_WITNESS_SCHEMA_V1)
RETENTION_SCHEMA = "mumei-demo.baseline-witness-retention-evaluation/v0"
ITERATION1_SCHEMA = "mumei-demo.replacement-implementation-recheck/v0"
CANDIDATE_MANIFEST_SCHEMA = "mumei-demo.iteration2-candidate-manifest/v0"
REFUSALS_SCHEMA = "mumei-demo.iteration2-generation-refusals/v0"
MODEL_REFUSAL_REJECTION_PREFIX = "model declared FAIL"
CANONICALIZATION = "json-utf8-sort-keys-compact-excluding-plan_digest"
CANONICALIZATION_SPEC = (
    "portable canonical JSON: UTF-8 encoding, object keys sorted lexicographically at every depth, "
    "compact separators (no whitespace), integers in minimal decimal form, floats prohibited, "
    "the top-level plan_digest key excluded from the digested payload — implementation-independent"
)
REPLAY_WITNESS_BOUNDARY = (
    "requires-region non-emptiness scaffolding only — never correctness, adequacy, "
    "detection, separation, resolution, or semantic-equivalence evidence; control "
    "failure is never promoted to resolution"
)
RETENTION_BOUNDARY = (
    "pinned baseline defect witness retention evaluation only — never correctness, "
    "adequacy, separation, resolution, detection, host correctness, or "
    "semantic-equivalence evidence; the witness is a caller-supplied fixture "
    "witness whatever its provenance class"
)
VISIBLE_ROWS_BOUNDARY = (
    "iteration-1 outcome knowledge is a declared binary-visibility input to the "
    "generation policy only — one-way flow, never confirmatory evidence, never "
    "post-hoc tuning"
)
ALLOWED_CLASSIFICATIONS = {
    "false_acceptance_resolution",
    "over_strengthening_indicator",
    "regression",
    "correct_behavior_retained",
    "not_resolved",
    "not_established",
}
COHORT_NAMES = ("training", "confirmatory", "held_out", "auxiliary")
MERGED_FIELD_NAMES = {"outcome", "merged_outcome", "post_replacement_outcome"}
BASELINE_OUTCOMES = {"proven", "refuted", "inconclusive"}
POST_OUTCOMES = {"proven", "refuted", "inconclusive", "unknown", "timeout"}
RETENTION_VOCABULARY = {"retained", "excluded", "unknown", "not_established"}
VACUITY_VOCABULARY = {"nonempty_witness_replayed", "witness_inconsistent", "unknown", "not_established"}
# Producer v2 schema #593 exact-shape assumptions are isolated here rather than
# embedded in control flow, so future schema amendments have one consumer-side update seam.
WITNESS_PROVENANCE_CLASSES = {"mumei_counterexample_on_buggy", "hand_picked", "undeclared", "synthetic"}
CANDIDATE_PROVENANCE_CLASSES = {"synthetic", "producer_declared"}
PRODUCER_DECLARED_TRUST_BASIS = "producer_declaration_only_not_machine_verified"
REQUIRED_INVALIDATION_RULES = [
    "pre-evaluation access to held_out rows or artifacts invalidates the plan",
    "post-outcome modification of candidates, cohorts, decision table or denominators invalidates the plan",
    "post-freeze expansion of declared visible rows invalidates the plan",
    "any digest mismatch in pinned artifacts invalidates the plan",
]
EXECUTOR_MODES = {"synthetic_no_measurement", "pinned_binary"}
PLAN_TOP_LEVEL_KEYS = {
    "schema_version", "declared_iteration1_visible_rows", "candidate_generation", "cohorts",
    "classification", "vacuity_control", "admission_vocabulary_boundary", "digest_manifest",
    "negative_controls", "post_outcome_invalidation", "arithmetic_semantics_assumption",
    "measurement_executor",
}
COHORT_EXACT_KEYS = {"keys", "denominators", "baseline_labels", "baseline_labels_binding", "baseline_composition", "role", "selection_rule"}
BASELINE_BINDING_KEYS = {"artifact_schema", "artifact_reference", "sha256", "row_mapping"}
REPORT_TOP_LEVEL_KEYS = {"schema_version", "evaluation_plan_digest", "cohort", "rows", "aggregation", "synthetic"}
REPORT_ROW_KEYS = {
    "cohort_key", "baseline_label_reference", "post_replacement_buggy_outcome",
    "post_replacement_fixed_outcome", "operational_failure", "vacuity_control_evidence",
    "baseline_witness_retention", "classification", "evidence_artifacts",
    "candidate_artifact",
}
EVALUATOR_IDENTITY = "evaluate_baseline_witness_retention.py@v0"
BUNDLE_BOUNDARY = (
    "explicit synthetic consumer fixture for independent re-check machinery only — never real iteration-2 "
    "candidate cohort, baseline, measurement, resolution, correctness, adequacy, approval, separation, "
    "detection, or semantic-equivalence evidence"
)
REAL_SHAPED_BUNDLE_BOUNDARY = (
    "real-shaped iteration-2 evidence bundle — consumer verifies internal consistency, digest integrity, "
    "schema exactness, and artifact-byte verdict agreement only; producer declarations and semantic properties "
    "remain unverified"
)
ROW_REFERENCE_PATTERN = re.compile(r"^rows\[id=([A-Z0-9]+-D[0-9]+),run=([1-9][0-9]*)\]$")
PRODUCER_REFERENCE_COMMIT = "5e6fbc6f750e58aae8ef316e74a5028113ba0904"
CONDITION_KEYS = {
    "solver_operational_failure", "vacuity_control_failure", "baseline_false_acceptance",
    "baseline_correct_behavior", "post_buggy", "post_fixed",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_bytes(plan: dict) -> bytes:
    payload = {key: value for key, value in plan.items() if key != "plan_digest"}
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def plan_digest(plan: dict) -> str:
    return sha256_bytes(canonical_bytes(plan))


def valid_sha256(value) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def exact_keys(obj, expected: set, path: str, problems: list) -> bool:
    if not isinstance(obj, dict):
        problems.append(f"{path}: expected object")
        return False
    if set(obj) != expected:
        problems.append(f"{path}: shape mismatch; missing={sorted(expected - set(obj))} unknown={sorted(set(obj) - expected)}")
        return False
    return True


def reject_dupes(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"duplicate JSON object key {key!r}")
        out[key] = value
    return out


def reject_constant(value):
    raise ValueError(f"non-finite JSON constant {value!r}")


def reject_float(value):
    raise ValueError("floats are prohibited by canonical JSON evidence rules")


def parse_strict(data: bytes, label: str, problems: list):
    try:
        return json.loads(
            data.decode("utf-8"),
            object_pairs_hook=reject_dupes,
            parse_constant=reject_constant,
            parse_float=reject_float,
        )
    except (ValueError, UnicodeDecodeError) as exc:
        problems.append(f"{label}: strict JSON parse failed (malformed, duplicate keys, float, or non-finite value): {exc}")
        return None


def cohort_key(item) -> str | None:
    if not isinstance(item, dict) or set(item) != {"id", "run"}:
        return None
    cid, run = item.get("id"), item.get("run")
    if not isinstance(cid, str) or not re.fullmatch(r"[A-Z0-9]+-D[0-9]+", cid):
        return None
    if not isinstance(run, int) or isinstance(run, bool) or run < 1:
        return None
    return f"{cid}/run{run}"


def scan_merged(value, path: str, problems: list) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}.{key}" if path else key
            if key in MERGED_FIELD_NAMES:
                problems.append(f"{child_path}: merged outcome fields are prohibited")
            if key in {"buggy_outcome", "fixed_outcome"} and not (
                "baseline_labels" in child_path or "baseline_label_reference" in child_path or "baseline_label" in child_path
            ):
                problems.append(f"{child_path}: bare outcome field outside frozen baseline-label evidence position")
            scan_merged(child, child_path, problems)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            scan_merged(child, f"{path}[{index}]", problems)


def matches(conditions: dict, state: dict) -> bool:
    for key, want in conditions.items():
        got = state[key]
        if want == "any":
            continue
        if key in ("post_buggy", "post_fixed"):
            positive = {"post_buggy": "refuted", "post_fixed": "proven"}[key]
            negative = {"post_buggy": "not_refuted", "post_fixed": "not_proven"}[key]
            if want == positive and got is not True:
                return False
            if want == negative and got is not False:
                return False
        elif got is not want:
            return False
    return True


def classify_with_table(table: list, state: dict):
    for rule in sorted(table, key=lambda row: row["precedence"]):
        if matches(rule["conditions"], state):
            return rule["classification"]
    return None


def canonical_oracle(state: dict) -> str:
    if state["solver_operational_failure"] or state["vacuity_control_failure"]:
        return "not_established"
    if state["baseline_false_acceptance"]:
        if state["post_buggy"] is True:
            return "false_acceptance_resolution" if state["post_fixed"] is True else "over_strengthening_indicator"
        return "not_resolved"
    if state["baseline_correct_behavior"]:
        if state["post_buggy"] is True and state["post_fixed"] is True:
            return "correct_behavior_retained"
        return "regression"
    return "not_established"


def validate_decision_table(table, problems: list) -> None:
    if not isinstance(table, list) or not table:
        problems.append("classification.decision_table: expected non-empty array")
        return
    parsed = []
    precedences = []
    for index, row in enumerate(table):
        path = f"classification.decision_table[{index}]"
        if not exact_keys(row, {"precedence", "classification", "conditions", "role"}, path, problems):
            continue
        precedence = row["precedence"]
        if not isinstance(precedence, int) or isinstance(precedence, bool):
            problems.append(f"{path}.precedence: must be integer")
            continue
        precedences.append(precedence)
        if row["classification"] not in ALLOWED_CLASSIFICATIONS:
            problems.append(f"{path}.classification: undefined classification")
            continue
        if row["role"] not in {"guard", "decision", "catchall"}:
            problems.append(f"{path}.role: must be guard, decision, or catchall")
        conditions = row["conditions"]
        if not isinstance(conditions, dict) or not set(conditions) <= CONDITION_KEYS:
            problems.append(f"{path}.conditions: undeclared condition keys")
            continue
        valid = True
        for key, value in conditions.items():
            if key in ("post_buggy", "post_fixed"):
                positive = {"post_buggy": "refuted", "post_fixed": "proven"}[key]
                negative = {"post_buggy": "not_refuted", "post_fixed": "not_proven"}[key]
                if value not in (positive, negative, "any"):
                    problems.append(f"{path}.conditions.{key}: refuted/not-proven tokens malformed or confused")
                    valid = False
            elif value not in (True, False, "any"):
                problems.append(f"{path}.conditions.{key}: must be true, false, or any")
                valid = False
        if valid:
            parsed.append(row)
    if len(precedences) != len(set(precedences)):
        problems.append("classification.decision_table: duplicate precedence")
    catchalls = [row for row in parsed if row["role"] == "catchall"]
    if len(catchalls) != 1:
        problems.append("classification.decision_table: exactly one catchall required")
    elif parsed:
        if catchalls[0] is not max(parsed, key=lambda row: row["precedence"]):
            problems.append("classification.decision_table: catchall must have last precedence")
        if catchalls[0]["classification"] != "not_established" or catchalls[0]["conditions"] != {}:
            problems.append("classification.decision_table: catchall must be empty-condition not_established")
    for row in parsed:
        if row["role"] == "guard" and row["classification"] != "not_established":
            problems.append("classification.decision_table: guard rules must classify not_established")
    if not parsed:
        return
    for solver in (True, False):
        for vacuity in (True, False):
            for fa in (True, False):
                for correct in (True, False):
                    for buggy in (True, False):
                        for fixed in (True, False):
                            state = {
                                "solver_operational_failure": solver,
                                "vacuity_control_failure": vacuity,
                                "baseline_false_acceptance": fa,
                                "baseline_correct_behavior": correct,
                                "post_buggy": buggy,
                                "post_fixed": fixed,
                            }
                            got = classify_with_table(parsed, state)
                            if got is None:
                                problems.append(f"classification.decision_table: no rule covers state {state}")
                                return
                            if fa and correct:
                                continue
                            want = canonical_oracle(state)
                            if got != want:
                                problems.append(f"classification.decision_table: oracle mismatch at {state}: got {got}, want {want}")
                                return


def validate_visible_rows(obj, problems: list) -> None:
    path = "declared_iteration1_visible_rows"
    if not exact_keys(obj, {"rows", "visibility", "boundary", "post_hoc_tuning_prohibited"}, path, problems):
        return
    if obj["visibility"] != "binary":
        problems.append(f"{path}.visibility: must be binary")
    if obj["boundary"] != VISIBLE_ROWS_BOUNDARY:
        problems.append(f"{path}.boundary: must match canonical visible-rows boundary verbatim")
    if obj["post_hoc_tuning_prohibited"] is not True:
        problems.append(f"{path}.post_hoc_tuning_prohibited: must be true")
    if not isinstance(obj["rows"], list):
        problems.append(f"{path}.rows: expected array")
        return
    seen = set()
    for index, item in enumerate(obj["rows"]):
        rendered = cohort_key(item)
        if rendered is None:
            problems.append(f"{path}.rows[{index}]: malformed cohort key")
        elif rendered in seen:
            problems.append(f"{path}.rows[{index}]: duplicate visible row")
        else:
            seen.add(rendered)


def validate_cohort(name: str, cohort, problems: list) -> set:
    path = f"cohorts.{name}"
    keys = set()
    expected = COHORT_EXACT_KEYS
    if not exact_keys(cohort, expected, path, problems):
        return keys
    if cohort["role"] != name:
        problems.append(f"{path}.role: must exactly equal cohort name")
    selection = cohort["selection_rule"]
    if exact_keys(selection, {"kind", "rule_text", "outcome_blind"}, f"{path}.selection_rule", problems):
        if selection["kind"] != "deterministic_outcome_blind" or selection["outcome_blind"] is not True:
            problems.append(f"{path}.selection_rule: must be deterministic and outcome-blind")
        if not isinstance(selection["rule_text"], str) or not selection["rule_text"]:
            problems.append(f"{path}.selection_rule.rule_text: required non-empty string")
    raw_keys = cohort["keys"]
    if not isinstance(raw_keys, list) or not raw_keys:
        problems.append(f"{path}.keys: empty cohort denominator prohibited")
        return keys
    rendered_keys = []
    for index, item in enumerate(raw_keys):
        rendered = cohort_key(item)
        if rendered is None:
            problems.append(f"{path}.keys[{index}]: malformed cohort key")
        else:
            rendered_keys.append(rendered)
    if len(rendered_keys) != len(set(rendered_keys)):
        problems.append(f"{path}.keys: duplicate cohort key")
    keys = set(rendered_keys)
    denominators = cohort["denominators"]
    if exact_keys(denominators, {"rows", "distinct_defects"}, f"{path}.denominators", problems):
        rows = denominators["rows"]
        distinct = denominators["distinct_defects"]
        defect_count = len({key.split("/run", 1)[0] for key in keys})
        if rows != len(keys):
            problems.append(f"{path}.denominators.rows: expected {len(keys)}, got {rows!r}")
        if distinct != defect_count:
            problems.append(f"{path}.denominators.distinct_defects: expected {defect_count}, got {distinct!r}")
        if not rows or not distinct:
            problems.append(f"{path}.denominators: empty denominator prohibited")
    labels = cohort["baseline_labels"]
    if not isinstance(labels, dict) or set(labels) != keys:
        problems.append(f"{path}.baseline_labels: must exactly cover cohort keys")
    else:
        for key, label in labels.items():
            lp = f"{path}.baseline_labels.{key}"
            if not exact_keys(label, {"buggy_outcome", "fixed_outcome", "is_false_acceptance", "is_correct_behavior"}, lp, problems):
                continue
            if label["buggy_outcome"] not in BASELINE_OUTCOMES or label["fixed_outcome"] not in BASELINE_OUTCOMES:
                problems.append(f"{lp}: unknown baseline outcome")
            if not isinstance(label["is_false_acceptance"], bool) or not isinstance(label["is_correct_behavior"], bool):
                problems.append(f"{lp}: baseline booleans must be primary frozen booleans")
            elif label["is_false_acceptance"] and label["is_correct_behavior"]:
                problems.append(f"{lp}: false_acceptance and correct_behavior mutually exclusive")
    composition = cohort["baseline_composition"]
    cp = f"{path}.baseline_composition"
    comp_keys = {"false_acceptance_rows", "correct_behavior_rows", "false_acceptance_distinct_defects", "correct_behavior_distinct_defects", "unclassified_rows"}
    if exact_keys(composition, comp_keys, cp, problems) and isinstance(labels, dict) and set(labels) == keys:
        fa = [k for k, label in labels.items() if label.get("is_false_acceptance") is True]
        correct = [k for k, label in labels.items() if label.get("is_correct_behavior") is True]
        unclassified = [k for k, label in labels.items() if not label.get("is_false_acceptance") and not label.get("is_correct_behavior")]
        expected_comp = {
            "false_acceptance_rows": len(fa),
            "correct_behavior_rows": len(correct),
            "false_acceptance_distinct_defects": len({k.split("/run", 1)[0] for k in fa}),
            "correct_behavior_distinct_defects": len({k.split("/run", 1)[0] for k in correct}),
            "unclassified_rows": len(unclassified),
        }
        for fact, want in expected_comp.items():
            got = composition.get(fact)
            if not isinstance(got, int) or isinstance(got, bool) or got < 0 or got != want:
                problems.append(f"{cp}.{fact}: expected {want}, got {got!r}")

    binding = cohort["baseline_labels_binding"]
    bp = f"{path}.baseline_labels_binding"
    if exact_keys(binding, BASELINE_BINDING_KEYS, bp, problems):
        if not isinstance(binding["artifact_schema"], str) or not binding["artifact_schema"]:
            problems.append(f"{bp}.artifact_schema: required")
        if not isinstance(binding["artifact_reference"], str) or not binding["artifact_reference"]:
            problems.append(f"{bp}.artifact_reference: required")
        if not valid_sha256(binding["sha256"]):
            problems.append(f"{bp}.sha256: malformed")
        mapping = binding["row_mapping"]
        if not isinstance(mapping, dict) or set(mapping) != keys:
            problems.append(f"{bp}.row_mapping: must exactly cover cohort keys")
        elif not all(isinstance(value, str) and value for value in mapping.values()):
            problems.append(f"{bp}.row_mapping: references must be non-empty strings")
    return keys


def validate_plan(plan, problems: list, refusal_aware: bool = False) -> None:
    if not isinstance(plan, dict):
        problems.append("plan: expected object")
        return
    expected = set(PLAN_TOP_LEVEL_KEYS)
    if "plan_digest" in plan:
        expected.add("plan_digest")
    digest_before_shape = plan_digest(plan)
    lane_aware_round7 = digest_before_shape in ROUND7_LANE_PLAN_DIGESTS
    if lane_aware_round7:
        expected.add("lane")
    exact_keys(plan, expected, "plan", problems)
    if lane_aware_round7 and plan.get("lane") != ROUND7_LANE_PLAN_DIGESTS[digest_before_shape]:
        problems.append("plan.lane: does not match the pinned round-7 lane-compat digest")
    elif "lane" in plan and not lane_aware_round7:
        problems.append("plan.lane: lane key accepted only for pinned round-7 compatibility digests")
    if plan.get("schema_version") != PLAN_SCHEMA:
        problems.append("plan.schema_version: unknown schema")
    validate_visible_rows(plan.get("declared_iteration1_visible_rows"), problems)

    generation = plan.get("candidate_generation")
    provenance_class = None
    executor_mode = None
    generation_keys = {"policy_id", "candidate_bytes", "provenance", "policy_document"}
    if refusal_aware:
        generation_keys |= {"refusals", "refused_rows"}
    if exact_keys(generation, generation_keys, "candidate_generation", problems):
        if not isinstance(generation["policy_id"], str) or not generation["policy_id"]:
            problems.append("candidate_generation.policy_id: required")
        candidate_bytes = generation["candidate_bytes"]
        if exact_keys(candidate_bytes, {"manifest_digest", "manifest_reference", "byte_count"}, "candidate_generation.candidate_bytes", problems):
            if not valid_sha256(candidate_bytes["manifest_digest"]):
                problems.append("candidate_generation.candidate_bytes.manifest_digest: malformed")
            if not isinstance(candidate_bytes["manifest_reference"], str) or not candidate_bytes["manifest_reference"]:
                problems.append("candidate_generation.candidate_bytes.manifest_reference: required non-empty string")
            if not isinstance(candidate_bytes["byte_count"], int) or isinstance(candidate_bytes["byte_count"], bool) or candidate_bytes["byte_count"] < 1:
                problems.append("candidate_generation.candidate_bytes.byte_count: must be positive integer")
        provenance = generation["provenance"]
        if not isinstance(provenance, dict) or provenance.get("class") not in CANDIDATE_PROVENANCE_CLASSES:
            problems.append("candidate_generation.provenance.class: missing or outside candidate provenance classes")
        else:
            provenance_class = provenance.get("class")
            if provenance_class == "producer_declared" and provenance.get("trust_basis") != PRODUCER_DECLARED_TRUST_BASIS:
                problems.append("candidate_generation.provenance.trust_basis: producer_declared requires producer_declaration_only_not_machine_verified")
        policy_document = generation.get("policy_document")
        if policy_document is None:
            if provenance_class != "synthetic":
                problems.append("candidate_generation.policy_document: required for non-synthetic provenance")
        elif exact_keys(policy_document, {"reference", "sha256"}, "candidate_generation.policy_document", problems):
            if not isinstance(policy_document["reference"], str) or not policy_document["reference"]:
                problems.append("candidate_generation.policy_document.reference: required non-empty string")
            if not valid_sha256(policy_document["sha256"]):
                problems.append("candidate_generation.policy_document.sha256: malformed")

    if refusal_aware and isinstance(generation, dict):
        is_synthetic_generation = provenance_class == "synthetic"
        refusals_pin = generation.get("refusals")
        if refusals_pin is None:
            if not is_synthetic_generation:
                problems.append("candidate_generation.refusals: required for non-synthetic provenance")
        elif exact_keys(refusals_pin, {"reference", "sha256", "byte_count"}, "candidate_generation.refusals", problems):
            if not isinstance(refusals_pin["reference"], str) or not refusals_pin["reference"]:
                problems.append("candidate_generation.refusals.reference: required non-empty string")
            if not valid_sha256(refusals_pin["sha256"]):
                problems.append("candidate_generation.refusals.sha256: malformed")
            rbc = refusals_pin["byte_count"]
            if not isinstance(rbc, int) or isinstance(rbc, bool) or rbc < 1:
                problems.append("candidate_generation.refusals.byte_count: must be positive integer")
        refused_rows = generation.get("refused_rows")
        if refused_rows is None:
            if not is_synthetic_generation:
                problems.append("candidate_generation.refused_rows: required for non-synthetic provenance")
        elif not isinstance(refused_rows, list):
            problems.append("candidate_generation.refused_rows: must be an array of cohort keys")
        else:
            seen_refused = set()
            for rindex, rkey in enumerate(refused_rows):
                if not isinstance(rkey, str) or not re.fullmatch(r"[A-Z0-9]+-D[0-9]+/run[0-9]+", rkey):
                    problems.append(f"candidate_generation.refused_rows[{rindex}]: malformed cohort key")
                elif rkey in seen_refused:
                    problems.append(f"candidate_generation.refused_rows[{rindex}]: duplicate key {rkey}")
                else:
                    seen_refused.add(rkey)
            if refused_rows and not isinstance(refusals_pin, dict):
                problems.append("candidate_generation.refused_rows: non-empty refused keys require pinned refusals artifact")

    cohorts = plan.get("cohorts")
    key_sets = {}
    all_keys = {}
    if exact_keys(cohorts, set(COHORT_NAMES), "cohorts", problems):
        for name in COHORT_NAMES:
            key_sets[name] = validate_cohort(name, cohorts[name], problems)
            for key in key_sets[name]:
                if key in all_keys:
                    problems.append(f"cohorts: key {key} overlaps {all_keys[key]} and {name}")
                all_keys[key] = name
        visible = plan.get("declared_iteration1_visible_rows") or {}
        visible_keys = {cohort_key(row) for row in visible.get("rows", []) if cohort_key(row)} if isinstance(visible, dict) else set()
        if not visible_keys <= key_sets.get("training", set()):
            problems.append("cohorts.training: declared visible rows must be training-only")
        if visible_keys & key_sets.get("held_out", set()):
            problems.append("cohorts.held_out: declared visible rows must never enter held_out")

    classification = plan.get("classification")
    if exact_keys(classification, {"schema_version", "decision_table", "not_established_rules", "merged_outcome_fields_prohibited"}, "classification", problems):
        if classification["schema_version"] != CLASSIFICATION_SCHEMA:
            problems.append("classification.schema_version: unknown schema")
        validate_decision_table(classification["decision_table"], problems)
        rules = classification["not_established_rules"]
        if not isinstance(rules, list) or not rules or not all(isinstance(rule, str) and rule for rule in rules):
            problems.append("classification.not_established_rules: required non-empty string array")
        prohibited = classification["merged_outcome_fields_prohibited"]
        if not isinstance(prohibited, list) or not all(isinstance(item, str) for item in prohibited) or not MERGED_FIELD_NAMES <= set(prohibited):
            problems.append("classification.merged_outcome_fields_prohibited: must prohibit canonical merged names")

    vacuity = plan.get("vacuity_control")
    if exact_keys(vacuity, {"procedure", "failure_classification", "resolution_promotion_prohibited", "verdict_vocabulary"}, "vacuity_control", problems):
        if vacuity["failure_classification"] != "not_established" or vacuity["resolution_promotion_prohibited"] is not True:
            problems.append("vacuity_control: failure must be not_established and resolution promotion prohibited")
        if not isinstance(vacuity["verdict_vocabulary"], list) or set(vacuity["verdict_vocabulary"]) != VACUITY_VOCABULARY:
            problems.append("vacuity_control.verdict_vocabulary: must exactly equal direct requires-witness vocabulary")
        if not isinstance(vacuity["procedure"], str) or not vacuity["procedure"]:
            problems.append("vacuity_control.procedure: required")

    boundary = plan.get("admission_vocabulary_boundary")
    if exact_keys(boundary, {"retention_vocabulary", "vacuity_vocabulary", "direct_injection_prohibited", "retention_source"}, "admission_vocabulary_boundary", problems):
        if not isinstance(boundary["retention_vocabulary"], list) or set(boundary["retention_vocabulary"]) != RETENTION_VOCABULARY:
            problems.append("admission_vocabulary_boundary.retention_vocabulary: exact vocabulary mismatch")
        if not isinstance(boundary["vacuity_vocabulary"], list) or set(boundary["vacuity_vocabulary"]) != VACUITY_VOCABULARY:
            problems.append("admission_vocabulary_boundary.vacuity_vocabulary: exact vocabulary mismatch")
        if boundary["direct_injection_prohibited"] is not True:
            problems.append("admission_vocabulary_boundary.direct_injection_prohibited: must be true")
        if boundary["retention_source"] != "baseline_defect_witness_retention_evaluator_only":
            problems.append("admission_vocabulary_boundary.retention_source: must pin baseline retention evaluator only")

    digest_manifest = plan.get("digest_manifest")
    if exact_keys(digest_manifest, {"canonicalization", "canonicalization_spec", "plan_digest_algorithm"}, "digest_manifest", problems):
        if digest_manifest["canonicalization"] != CANONICALIZATION:
            problems.append("digest_manifest.canonicalization: unknown canonicalization")
        if digest_manifest["canonicalization_spec"] != CANONICALIZATION_SPEC:
            problems.append("digest_manifest.canonicalization_spec: must match portable canonicalization verbatim")
        if digest_manifest["plan_digest_algorithm"] != "sha256":
            problems.append("digest_manifest.plan_digest_algorithm: must be sha256")
    assumption = plan.get("arithmetic_semantics_assumption")
    if not isinstance(assumption, str) or "unpinned" not in assumption:
        problems.append("plan.arithmetic_semantics_assumption: must state unpinned arithmetic semantics")
    if not isinstance(plan.get("negative_controls"), (list, dict)) or not plan.get("negative_controls"):
        problems.append("plan.negative_controls: required non-empty structure")
    executor = plan.get("measurement_executor")
    if not isinstance(executor, dict):
        problems.append("measurement_executor: required object")
    else:
        executor_mode = executor.get("mode")
        if executor_mode == "synthetic_no_measurement":
            exact_keys(executor, {"mode"}, "measurement_executor", problems)
        elif executor_mode == "pinned_binary":
            if exact_keys(executor, {"mode", "source_commit", "binary_sha256", "version"}, "measurement_executor", problems):
                commit = executor.get("source_commit")
                if not isinstance(commit, str) or len(commit) != 40 or any(c not in "0123456789abcdef" for c in commit):
                    problems.append("measurement_executor.source_commit: must be exact 40-char lowercase hex commit")
                if not valid_sha256(executor.get("binary_sha256")):
                    problems.append("measurement_executor.binary_sha256: malformed")
                if not isinstance(executor.get("version"), str) or not executor.get("version"):
                    problems.append("measurement_executor.version: required non-empty string")
        elif executor_mode not in EXECUTOR_MODES:
            problems.append("measurement_executor.mode: missing or unknown mode")

    if provenance_class == "synthetic":
        if executor_mode != "synthetic_no_measurement":
            problems.append("executor/provenance coherence: synthetic candidates require synthetic_no_measurement executor")
        if generation.get("policy_document") is not None:
            problems.append("executor/provenance coherence: synthetic dry-run must carry null policy_document")
    elif provenance_class == "producer_declared":
        if executor_mode != "pinned_binary":
            problems.append("executor/provenance coherence: producer_declared candidates require pinned_binary executor")
        if not isinstance(generation.get("policy_document"), dict):
            problems.append("executor/provenance coherence: producer_declared requires pinned policy_document")
        if refusal_aware:
            if not isinstance(generation.get("refusals"), dict):
                problems.append("executor/provenance coherence: producer_declared requires pinned refusals artifact")
            if not isinstance(generation.get("refused_rows"), list):
                problems.append("executor/provenance coherence: producer_declared requires refused_rows accounting")

    invalidation = plan.get("post_outcome_invalidation")
    if not isinstance(invalidation, dict) or set(invalidation) != {"rules"}:
        problems.append("post_outcome_invalidation: exact object shape {rules} required")
    else:
        rules = invalidation.get("rules")
        if not isinstance(rules, list) or not rules or not all(isinstance(rule, str) and rule for rule in rules):
            problems.append("post_outcome_invalidation.rules: required non-empty exact string array")
        else:
            if len(rules) != len(set(rules)):
                problems.append("post_outcome_invalidation.rules: duplicate rules prohibited")
            for required in REQUIRED_INVALIDATION_RULES:
                if required not in rules:
                    problems.append(f"post_outcome_invalidation.rules: missing required verbatim rule {required!r}")
    scan_merged(plan.get("cohorts"), "plan.cohorts", problems)
    scan_merged(plan.get("negative_controls"), "plan.negative_controls", problems)
    if "plan_digest" in plan:
        if not valid_sha256(plan["plan_digest"]):
            problems.append("plan.plan_digest: malformed")
        elif plan["plan_digest"] != plan_digest(plan):
            problems.append("plan.plan_digest: does not match canonical plan bytes")


def validate_report_shape(report, problems: list, refusal_aware: bool = False) -> None:
    if not isinstance(report, dict):
        problems.append("report: expected object")
        return
    report_keys = set(REPORT_TOP_LEVEL_KEYS)
    report_lane = ROUND7_LANE_PLAN_DIGESTS.get(report.get("evaluation_plan_digest"))
    if report_lane is not None:
        report_keys.add("lane")
    exact_keys(report, report_keys, "report", problems)
    if report_lane is not None and report.get("lane") != report_lane:
        problems.append("report.lane: does not match pinned round-7 plan lane")
    elif "lane" in report and report_lane is None:
        problems.append("report.lane: lane key accepted only for pinned round-7 compatibility digests")
    if report.get("schema_version") != REPORT_SCHEMA:
        problems.append("report.schema_version: unknown schema")
    if not valid_sha256(report.get("evaluation_plan_digest")):
        problems.append("report.evaluation_plan_digest: malformed")
    if report.get("cohort") not in COHORT_NAMES:
        problems.append("report.cohort: unknown cohort")
    if not isinstance(report.get("synthetic"), bool):
        problems.append("report.synthetic: explicit boolean required")
    scan_merged(report.get("aggregation"), "report.aggregation", problems)
    rows = report.get("rows")
    if not isinstance(rows, list) or not rows:
        problems.append("report.rows: expected non-empty array")
        return
    row_keys = REPORT_ROW_KEYS
    seen = set()
    for index, row in enumerate(rows):
        path = f"report.rows[{index}]"
        scan_merged(row, path, problems)
        if not exact_keys(row, row_keys, path, problems):
            continue
        rendered = cohort_key(row["cohort_key"])
        if rendered is None:
            problems.append(f"{path}.cohort_key: malformed")
        elif rendered in seen:
            problems.append(f"{path}.cohort_key: duplicate row")
        else:
            seen.add(rendered)
        ref = row["baseline_label_reference"]
        rp = f"{path}.baseline_label_reference"
        if exact_keys(ref, {"buggy_outcome", "fixed_outcome", "is_false_acceptance", "is_correct_behavior", "artifact_row_reference"}, rp, problems):
            if ref["buggy_outcome"] not in BASELINE_OUTCOMES or ref["fixed_outcome"] not in BASELINE_OUTCOMES:
                problems.append(f"{rp}: baseline outcomes outside frozen vocabulary")
            if not isinstance(ref["is_false_acceptance"], bool) or not isinstance(ref["is_correct_behavior"], bool):
                problems.append(f"{rp}: baseline booleans must be verbatim primary booleans")
            elif ref["is_false_acceptance"] and ref["is_correct_behavior"]:
                problems.append(f"{rp}: mutually exclusive baseline booleans both true")
            if not isinstance(ref["artifact_row_reference"], str) or not ref["artifact_row_reference"]:
                problems.append(f"{rp}.artifact_row_reference: required")
        for field in ("post_replacement_buggy_outcome", "post_replacement_fixed_outcome"):
            if row[field] not in POST_OUTCOMES:
                problems.append(f"{path}.{field}: unknown post-replacement outcome")
        if row["operational_failure"] is not None and (not isinstance(row["operational_failure"], str) or not row["operational_failure"]):
            problems.append(f"{path}.operational_failure: must be null or non-empty reason")
        vac = row["vacuity_control_evidence"]
        vp = f"{path}.vacuity_control_evidence"
        if exact_keys(vac, {"verdict", "artifact_schema", "artifact_digest", "boundary"}, vp, problems):
            verdict = vac["verdict"]
            if verdict in {"retained", "excluded"}:
                problems.append(f"{vp}.verdict: retention vocabulary injected into vacuity evidence")
            elif verdict not in VACUITY_VOCABULARY:
                problems.append(f"{vp}.verdict: outside vacuity vocabulary")
            bytes_absent_control_failure = vac["artifact_digest"] is None and verdict in {"unknown", "not_established"}
            if bytes_absent_control_failure:
                problems.append(f"{vp}.artifact_digest: schema-valid bytes-absent vacuity verdict — consumer strict byte verification treats this as not verified")
            elif not valid_sha256(vac["artifact_digest"]):
                problems.append(f"{vp}.artifact_digest: malformed")
            if not bytes_absent_control_failure and vac["artifact_schema"] not in REPLAY_WITNESS_SCHEMAS:
                problems.append(f"{vp}.artifact_schema: must exactly equal replay witness artifact schema")
            if not bytes_absent_control_failure and vac["boundary"] != REPLAY_WITNESS_BOUNDARY:
                problems.append(f"{vp}.boundary: must match replay witness boundary verbatim")
        ret = row["baseline_witness_retention"]
        tp = f"{path}.baseline_witness_retention"
        ret_keys = {"verdict", "evaluator_identity", "artifact_schema", "artifact_digest", "witness_provenance_classification", "not_evaluated_reason"}
        has_reason_key = "artifact_reason" in ret
        if has_reason_key:
            ret_keys = ret_keys | {"artifact_reason"}
        if exact_keys(ret, ret_keys, tp, problems):
            if has_reason_key and ret["artifact_reason"] is not None and not isinstance(ret["artifact_reason"], str):
                problems.append(f"{tp}.artifact_reason: string or null required")
            verdict = ret["verdict"]
            if verdict in {"nonempty_witness_replayed", "witness_inconsistent"}:
                problems.append(f"{tp}.verdict: vacuity vocabulary injected into retention evidence")
            elif verdict not in RETENTION_VOCABULARY and verdict != "not_evaluated":
                problems.append(f"{tp}.verdict: outside retention vocabulary")
            if verdict == "not_evaluated":
                if not isinstance(ret["not_evaluated_reason"], str) or not ret["not_evaluated_reason"]:
                    problems.append(f"{tp}.not_evaluated_reason: required for not_evaluated")
            else:
                if ret["not_evaluated_reason"] is not None:
                    problems.append(f"{tp}.not_evaluated_reason: must be null when evaluated")
                if ret["evaluator_identity"] != EVALUATOR_IDENTITY:
                    problems.append(f"{tp}.evaluator_identity: exact evaluator identity mismatch")
                if ret["artifact_schema"] != RETENTION_SCHEMA:
                    problems.append(f"{tp}.artifact_schema: must exactly equal baseline retention artifact schema")
                if not valid_sha256(ret["artifact_digest"]):
                    problems.append(f"{tp}.artifact_digest: malformed")
                provenance = ret["witness_provenance_classification"]
                if provenance not in WITNESS_PROVENANCE_CLASSES:
                    problems.append(f"{tp}.witness_provenance_classification: outside pinned classes")
                elif provenance == "undeclared" and verdict in {"retained", "excluded"}:
                    problems.append(f"{tp}: undeclared provenance never yields retained/excluded")
        candidate = row["candidate_artifact"]
        cp = f"{path}.candidate_artifact"
        if exact_keys(candidate, {"reference", "sha256"}, cp, problems):
            if not isinstance(candidate["reference"], str) or not candidate["reference"]:
                problems.append(f"{cp}.reference: required non-empty string")
            if not valid_sha256(candidate["sha256"]):
                problems.append(f"{cp}.sha256: malformed")
        if row["classification"] not in ALLOWED_CLASSIFICATIONS:
            problems.append(f"{path}.classification: undefined classification")
        artifacts = row["evidence_artifacts"]
        if not isinstance(artifacts, list) or not artifacts:
            problems.append(f"{path}.evidence_artifacts: required non-empty array")
        else:
            for aindex, artifact in enumerate(artifacts):
                ap = f"{path}.evidence_artifacts[{aindex}]"
                if exact_keys(artifact, {"reference", "sha256"}, ap, problems):
                    if not isinstance(artifact["reference"], str) or not artifact["reference"]:
                        problems.append(f"{ap}.reference: required")
                    if not valid_sha256(artifact["sha256"]):
                        problems.append(f"{ap}.sha256: malformed")
    aggregation = report.get("aggregation")
    aggregation_keys = {"rows_measured", "distinct_defects", "cohort"}
    if refusal_aware:
        aggregation_keys.add("generation_refused")
    if exact_keys(aggregation, aggregation_keys, "report.aggregation", problems):
        if refusal_aware:
            gref = aggregation.get("generation_refused")
            if not isinstance(gref, list):
                problems.append("report.aggregation.generation_refused: array required")
            else:
                seen_gref = set()
                for gindex, gkey in enumerate(gref):
                    if not isinstance(gkey, str) or not re.fullmatch(r"[A-Z0-9]+-D[0-9]+/run[0-9]+", gkey):
                        problems.append(f"report.aggregation.generation_refused[{gindex}]: malformed cohort key")
                    elif gkey in seen_gref:
                        problems.append(f"report.aggregation.generation_refused[{gindex}]: duplicate cohort key")
                    else:
                        seen_gref.add(gkey)
        if aggregation["rows_measured"] != len(rows):
            problems.append("report.aggregation.rows_measured: mismatch")
        if aggregation["cohort"] != report.get("cohort"):
            problems.append("report.aggregation.cohort: mismatch")
        distinct = len({key.split("/run", 1)[0] for key in seen})
        if aggregation["distinct_defects"] != distinct:
            problems.append("report.aggregation.distinct_defects: mismatch")


def reapply_classification(table, row):
    ref = row["baseline_label_reference"]
    state = {
        "solver_operational_failure": row.get("operational_failure") is not None,
        "vacuity_control_failure": row["vacuity_control_evidence"]["verdict"] in {"unknown", "not_established", "witness_inconsistent"},
        "baseline_false_acceptance": bool(ref.get("is_false_acceptance")),
        "baseline_correct_behavior": bool(ref.get("is_correct_behavior")),
        "post_buggy": row["post_replacement_buggy_outcome"] == "refuted",
        "post_fixed": row["post_replacement_fixed_outcome"] == "proven",
    }
    return classify_with_table(table, state)


def validate_cross(report, plan, problems: list, refusal_aware: bool = False) -> None:
    if not isinstance(report, dict) or not isinstance(plan, dict):
        return
    if report.get("evaluation_plan_digest") != plan_digest(plan):
        problems.append("cross: report evaluation_plan_digest does not match canonical frozen plan digest")
    cohort_name = report.get("cohort")
    cohort = (plan.get("cohorts") or {}).get(cohort_name)
    if not isinstance(cohort, dict):
        problems.append("cross: report cohort absent from plan")
        return
    expected = {cohort_key(item) for item in cohort.get("keys", []) if cohort_key(item)}
    refused_rows = set(((plan.get("candidate_generation") or {}).get("refused_rows")) or []) if refusal_aware else set()
    refused_in_cohort = expected & refused_rows
    expected -= refused_in_cohort
    actual = {cohort_key(row.get("cohort_key")) for row in report.get("rows", []) if isinstance(row, dict) and cohort_key(row.get("cohort_key"))}
    if actual != expected:
        problems.append(f"cross: cohort coverage mismatch; missing={sorted(expected - actual)} unexpected={sorted(actual - expected)}")
    if actual & refused_in_cohort:
        problems.append("cross: measured rows overlap generation-refused keys")
    if refusal_aware:
        accounted = (report.get("aggregation") or {}).get("generation_refused")
        if not isinstance(accounted, list) or set(accounted) != refused_in_cohort or len(accounted) != len(set(accounted)):
            problems.append("cross: report aggregation generation_refused does not exactly account cohort refused keys")
    labels = cohort.get("baseline_labels") or {}
    mapping = ((cohort.get("baseline_labels_binding") or {}).get("row_mapping")) or {}
    table = ((plan.get("classification") or {}).get("decision_table")) or []
    for index, row in enumerate(report.get("rows", [])):
        if not isinstance(row, dict) or "baseline_label_reference" not in row:
            continue
        rendered = cohort_key(row.get("cohort_key"))
        ref = row["baseline_label_reference"]
        label = labels.get(rendered)
        if isinstance(label, dict):
            for field in ("buggy_outcome", "fixed_outcome", "is_false_acceptance", "is_correct_behavior"):
                if ref.get(field) != label.get(field):
                    problems.append(f"cross: rows[{index}] baseline {field} does not verbatim-match frozen plan label")
            if ref.get("artifact_row_reference") != mapping.get(rendered):
                problems.append(f"cross: rows[{index}] artifact_row_reference does not match frozen row_mapping")
        # Classification inputs are the frozen primary booleans from the plan,
        # never the report row's repeated copy or any outcome-pair rederivation.
        row_for_classification = dict(row)
        frozen_ref = dict(row.get("baseline_label_reference") or {})
        if isinstance(label, dict):
            frozen_ref["is_false_acceptance"] = label.get("is_false_acceptance")
            frozen_ref["is_correct_behavior"] = label.get("is_correct_behavior")
        row_for_classification["baseline_label_reference"] = frozen_ref
        reapplied = reapply_classification(table, row_for_classification)
        if reapplied is not None and row.get("classification") != reapplied:
            problems.append(f"cross: rows[{index}] classification {row.get('classification')!r} does not match re-applied frozen table {reapplied!r}")
        cls = row.get("classification")
        fa_defects = {key.split("/run", 1)[0] for key, label in labels.items() if isinstance(label, dict) and label.get("is_false_acceptance") is True}
        correct_defects = {key.split("/run", 1)[0] for key, label in labels.items() if isinstance(label, dict) and label.get("is_correct_behavior") is True}
        if cls in {"false_acceptance_resolution", "over_strengthening_indicator", "not_resolved"} and not fa_defects:
            problems.append(f"cross: rows[{index}] {cls} is structurally unmeasurable — consumer-recomputed cohort has zero false-acceptance distinct defects")
        if cls in {"correct_behavior_retained", "regression"} and not correct_defects:
            problems.append(f"cross: rows[{index}] {cls} is structurally unmeasurable — consumer-recomputed cohort has zero correct-behavior distinct defects")


def load_bundle(bundle: Path):
    problems = []
    contamination = []
    if evidence_containment.reject_symlink_contamination(bundle, "bundle", contamination):
        return None, {}, {}, problems + contamination
    pin_read = evidence_containment.pin_read_problems(bundle, "PINNED_SOURCE.json")
    if pin_read:
        return None, {}, {}, problems + [f"PINNED_SOURCE.json: {rp}" for rp in pin_read]
    pin_path = bundle / "PINNED_SOURCE.json"
    if not pin_path.exists():
        return None, {}, {}, ["bundle: PINNED_SOURCE.json absent"]
    pin = parse_strict(pin_path.read_bytes(), "PINNED_SOURCE.json", problems)
    if not isinstance(pin, dict) or pin.get("schema") not in SUPPORTED_BUNDLE_SCHEMAS:
        problems.append("bundle: schema missing or unsupported")
        return pin, {}, {}, problems
    exact_keys(pin, {"schema", "synthetic_fixture", "boundary", "producer_reference", "files"}, "bundle", problems)
    synthetic_fixture = pin.get("synthetic_fixture")
    if not isinstance(synthetic_fixture, bool):
        problems.append("bundle.synthetic_fixture: explicit boolean required")
    expected_boundary = BUNDLE_BOUNDARY if synthetic_fixture is True else REAL_SHAPED_BUNDLE_BOUNDARY
    if pin.get("boundary") != expected_boundary:
        problems.append("bundle.boundary: exact synthetic/real-shaped non-promotion boundary mismatch")
    producer = pin.get("producer_reference")
    if exact_keys(producer, {"repository", "merge_commit", "note"}, "bundle.producer_reference", problems):
        if producer.get("repository") != "mumei-lang/mumei-demo":
            problems.append("bundle.producer_reference: unexpected producer schema reference revision")
        elif producer.get("merge_commit") == PRODUCER_REFERENCE_COMMIT and pin.get("schema") == BUNDLE_SCHEMA:
            pass
        else:
            producer_compat.validate_producer_reference(pin, producer, "measurement", problems, "bundle.producer_reference")
    files = pin.get("files")
    if not isinstance(files, list) or not files:
        problems.append("bundle.files: expected non-empty array")
        return pin, {}, {}, problems
    roles = {}
    artifacts = {}
    for index, entry in enumerate(files):
        path_label = f"bundle.files[{index}]"
        if not isinstance(entry, dict):
            problems.append(f"{path_label}: expected object")
            continue
        allowed = {"role", "path", "sha256"} | ({"reference"} if entry.get("role") == "artifact" else set())
        if set(entry) != allowed:
            problems.append(f"{path_label}: exact key mismatch")
            continue
        role = entry["role"]
        rel = entry["path"]
        if role not in {"plan", "report", "artifact"}:
            problems.append(f"{path_label}.role: unsupported")
        if evidence_containment.strict_relpath(rel) is None:
            problems.append(f"{path_label}.path: unsafe")
            continue
        read_problems = evidence_containment.pin_read_problems(bundle, rel)
        if read_problems:
            problems.extend(f"{path_label}.path: {rp}" for rp in read_problems)
            continue
        full = bundle / rel
        if not full.exists():
            problems.append(f"{path_label}: bytes missing at {rel}")
            continue
        data = full.read_bytes()
        actual = sha256_bytes(data)
        if actual != entry["sha256"]:
            problems.append(f"{path_label}: sha256 mismatch — artifact bytes do not match bundle manifest")
        item = {"path": rel, "bytes": data, "sha256": actual, "entry": entry}
        if role == "artifact":
            reference = entry.get("reference")
            if not isinstance(reference, str) or not reference:
                problems.append(f"{path_label}.reference: artifact reference required")
            elif reference in artifacts:
                problems.append(f"bundle: duplicate artifact reference {reference}")
            else:
                artifacts[reference] = item
        elif role in roles:
            problems.append(f"bundle: duplicate {role} file")
        else:
            roles[role] = item
    for required in ("plan", "report"):
        if required not in roles:
            problems.append(f"bundle: missing {required} bytes")
    return pin, roles, artifacts, problems


def artifact_json(item, label: str, problems: list):
    if item is None:
        problems.append(f"{label}: artifact bytes missing — producer declaration cannot be consumer-verified")
        return None
    return parse_strict(item["bytes"], label, problems)


def validate_refusals_chain(plan, artifacts, problems: list) -> set:
    """Verify the pinned generation-refusals artifact bytes and exact accounting keys.

    The FAIL response bytes themselves are never persisted; their digest and byte
    count are integrity/accounting evidence, never semantic evidence.
    """
    generation = (plan.get("candidate_generation") or {}) if isinstance(plan, dict) else {}
    pin = generation.get("refusals")
    declared_rows = generation.get("refused_rows")
    declared = {key for key in declared_rows if isinstance(key, str)} if isinstance(declared_rows, list) else set()
    if pin is None:
        return declared
    if not isinstance(pin, dict):
        return declared
    reference = pin.get("reference")
    item = artifacts.get(reference)
    if item is None:
        problems.append("candidate_generation.refusals: referenced artifact bytes absent from bundle")
        return declared
    if sha256_bytes(item["bytes"]) != pin.get("sha256"):
        problems.append("candidate_generation.refusals: sha256 mismatch against referenced bytes")
    if len(item["bytes"]) != pin.get("byte_count"):
        problems.append("candidate_generation.refusals: byte_count mismatch against referenced bytes")
    document = artifact_json(item, "generation refusals artifact", problems)
    if not isinstance(document, dict):
        return declared
    if not exact_keys(document, {"schema_version", "entries"}, "generation_refusals", problems):
        return declared
    if document.get("schema_version") != REFUSALS_SCHEMA:
        problems.append("generation_refusals.schema_version: unknown schema")
    entries = document.get("entries")
    if not isinstance(entries, list):
        problems.append("generation_refusals.entries: expected array")
        return declared
    seen = set()
    for index, entry in enumerate(entries):
        path = f"generation_refusals.entries[{index}]"
        if not exact_keys(entry, {"cohort_key", "fail_bytes_sha256", "byte_count", "rejection_record"}, path, problems):
            continue
        rendered = cohort_key(entry["cohort_key"])
        if rendered is None:
            problems.append(f"{path}.cohort_key: malformed")
        elif rendered in seen:
            problems.append(f"{path}.cohort_key: duplicate key {rendered}")
        else:
            seen.add(rendered)
        if not valid_sha256(entry.get("fail_bytes_sha256")):
            problems.append(f"{path}.fail_bytes_sha256: malformed")
        byte_count = entry.get("byte_count")
        if not isinstance(byte_count, int) or isinstance(byte_count, bool) or byte_count < 1:
            problems.append(f"{path}.byte_count: must be positive integer")
        record = entry.get("rejection_record")
        if not isinstance(record, str) or not record.startswith(MODEL_REFUSAL_REJECTION_PREFIX):
            problems.append(f"{path}.rejection_record: must be the verbatim model-refusal rejection record")
    if seen != declared:
        problems.append(f"generation_refusals: coverage mismatch against plan refused_rows; missing={sorted(declared - seen)} extra={sorted(seen - declared)}")
    return declared


def validate_candidate_chain(plan, report, artifacts, problems: list, refusal_aware: bool = False, refused_keys=None) -> None:
    """Recompute the candidate manifest chain independently of producer output."""
    if not isinstance(plan, dict):
        return
    generation = plan.get("candidate_generation") or {}
    candidate = generation.get("candidate_bytes") or {}
    manifest_reference = candidate.get("manifest_reference")
    manifest_item = artifacts.get(manifest_reference)
    if manifest_item is None:
        problems.append("candidate_bytes: referenced manifest bytes absent from bundle")
        manifest_document = None
    else:
        if sha256_bytes(manifest_item["bytes"]) != candidate.get("manifest_digest"):
            problems.append("candidate_bytes: manifest raw sha256 mismatch against artifact bytes")
        if len(manifest_item["bytes"]) != candidate.get("byte_count"):
            problems.append("candidate_bytes: manifest byte_count mismatch against artifact bytes")
        manifest_document = artifact_json(manifest_item, "candidate manifest artifact", problems)

    entries = {}
    if isinstance(manifest_document, dict) and exact_keys(manifest_document, {"schema_version", "entries"}, "candidate_manifest", problems):
        if manifest_document.get("schema_version") != CANDIDATE_MANIFEST_SCHEMA:
            problems.append("candidate_manifest.schema_version: must exactly equal iteration2 candidate manifest schema")
        raw_entries = manifest_document.get("entries")
        if not isinstance(raw_entries, list):
            problems.append("candidate_manifest.entries: expected array")
        elif not raw_entries and not refusal_aware:
            problems.append("candidate_manifest.entries: expected non-empty array")
        else:
            for index, entry in enumerate(raw_entries):
                ep = f"candidate_manifest.entries[{index}]"
                if not exact_keys(entry, {"cohort_key", "artifact_reference", "sha256", "byte_count"}, ep, problems):
                    continue
                rendered = cohort_key(entry["cohort_key"])
                if rendered is None:
                    problems.append(f"{ep}.cohort_key: malformed")
                elif rendered in entries:
                    problems.append(f"{ep}.cohort_key: duplicate key {rendered}")
                else:
                    entries[rendered] = entry
                if not isinstance(entry.get("artifact_reference"), str) or not entry.get("artifact_reference"):
                    problems.append(f"{ep}.artifact_reference: required non-empty string")
                if not valid_sha256(entry.get("sha256")):
                    problems.append(f"{ep}.sha256: malformed")
                byte_count = entry.get("byte_count")
                if not isinstance(byte_count, int) or isinstance(byte_count, bool) or byte_count < 1:
                    problems.append(f"{ep}.byte_count: must be positive integer")

    expected_keys = set()
    cohorts = plan.get("cohorts") or {}
    if isinstance(cohorts, dict):
        for cohort in cohorts.values():
            if isinstance(cohort, dict):
                expected_keys.update(cohort_key(item) for item in cohort.get("keys", []) if cohort_key(item))
    if refused_keys is None:
        refused_keys = validate_refusals_chain(plan, artifacts, problems) if refusal_aware else set()
    unknown_refused = refused_keys - expected_keys
    if unknown_refused:
        problems.append(f"candidate_generation.refused_rows: keys absent from frozen plan cohorts {sorted(unknown_refused)}")
    overlap_refused = set(entries) & refused_keys
    if overlap_refused:
        problems.append(f"candidate_manifest: adopted entries overlap generation-refused keys {sorted(overlap_refused)}")
    expected_adopted = expected_keys - refused_keys
    if entries.keys() != expected_adopted:
        problems.append(f"candidate_manifest: cohort key coverage mismatch; missing={sorted(expected_adopted - entries.keys())} extra={sorted(entries.keys() - expected_adopted)}")
    if refusal_aware and (set(entries) | refused_keys) != expected_keys:
        problems.append("generation exact coverage mismatch: adopted ∪ refused does not exactly equal frozen plan cohort keys")

    for key, entry in entries.items():
        reference = entry.get("artifact_reference")
        item = artifacts.get(reference)
        if item is None:
            problems.append(f"candidate_manifest.entries[{key}]: candidate artifact bytes absent from bundle")
            continue
        if sha256_bytes(item["bytes"]) != entry.get("sha256"):
            problems.append(f"candidate_manifest.entries[{key}]: candidate artifact sha256 mismatch")
        if len(item["bytes"]) != entry.get("byte_count"):
            problems.append(f"candidate_manifest.entries[{key}]: candidate artifact byte_count mismatch")

    if isinstance(report, dict):
        for index, row in enumerate(report.get("rows", [])):
            if not isinstance(row, dict):
                continue
            rendered = cohort_key(row.get("cohort_key"))
            entry = entries.get(rendered)
            candidate_row = row.get("candidate_artifact") or {}
            if entry is None:
                problems.append(f"report.rows[{index}].candidate_artifact: no manifest entry for row cohort key")
            elif candidate_row.get("reference") != entry.get("artifact_reference") or candidate_row.get("sha256") != entry.get("sha256"):
                problems.append(f"report.rows[{index}].candidate_artifact: does not exactly match manifest entry for row cohort key")

    policy = generation.get("policy_document")
    provenance = generation.get("provenance") or {}
    if provenance.get("class") == "producer_declared" and isinstance(policy, dict):
        item = artifacts.get(policy.get("reference"))
        if item is None:
            problems.append("candidate_generation.policy_document: referenced bytes absent from bundle")
        elif sha256_bytes(item["bytes"]) != policy.get("sha256"):
            problems.append("candidate_generation.policy_document: sha256 mismatch against referenced bytes")


def resolve_iteration1_row_reference(reference):
    """Resolve the #591 generator row reference form rows[id=<id>,run=<run>].
    Anything else is malformed — no invented artifact-row indirection is accepted."""
    if not isinstance(reference, str):
        return None
    match = ROW_REFERENCE_PATTERN.fullmatch(reference)
    if not match:
        return None
    return match.group(1), int(match.group(2))


def iteration1_rows_by_position(document):
    rows = document.get("rows") if isinstance(document, dict) else None
    if not isinstance(rows, list):
        return {}
    result = {}
    for row in rows:
        if isinstance(row, dict) and isinstance(row.get("id"), str) and isinstance(row.get("run"), int) and not isinstance(row.get("run"), bool):
            result[(row["id"], row["run"])] = row
    return result


def validate_iteration1_bindings(plan, artifacts, problems: list) -> None:
    if not isinstance(plan, dict):
        return
    cohorts = plan.get("cohorts") or {}
    cache = {}
    for cohort_name in COHORT_NAMES:
        cohort = cohorts.get(cohort_name) or {}
        binding = cohort.get("baseline_labels_binding") or {}
        reference = binding.get("artifact_reference")
        if not reference:
            continue
        item = artifacts.get(reference)
        if item is None:
            problems.append(f"baseline_labels_binding.{cohort_name}: iteration-1 artifact bytes absent — verified impossible")
            continue
        if sha256_bytes(item["bytes"]) != binding.get("sha256"):
            problems.append(f"baseline_labels_binding.{cohort_name}: iteration-1 artifact digest mismatch")
        if reference not in cache:
            cache[reference] = artifact_json(item, f"baseline artifact {reference}", problems)
        document = cache[reference]
        if not isinstance(document, dict):
            continue
        if binding.get("artifact_schema") != ITERATION1_SCHEMA:
            problems.append(f"baseline_labels_binding.{cohort_name}: artifact_schema must exactly equal {ITERATION1_SCHEMA}")
        if document.get("schema") != ITERATION1_SCHEMA:
            problems.append(f"baseline_labels_binding.{cohort_name}: iteration-1 artifact bytes schema mismatch")
        raw_rows = document.get("rows")
        rows = iteration1_rows_by_position(document)
        if isinstance(raw_rows, list):
            positions = [ (row.get("id"), row.get("run")) for row in raw_rows if isinstance(row, dict) ]
            if len(positions) != len(set(positions)):
                problems.append(f"baseline_labels_binding.{cohort_name}: iteration-1 artifact contains duplicate id/run rows")
        mapping = binding.get("row_mapping") or {}
        labels = cohort.get("baseline_labels") or {}
        for key, row_reference in mapping.items():
            position = resolve_iteration1_row_reference(row_reference)
            if position is None:
                problems.append(f"baseline_labels_binding.{cohort_name}.{key}: row_mapping reference is not the canonical rows[id=<id>,run=<run>] form")
                continue
            key_parts = key.rsplit("/run", 1)
            expected_position = (key_parts[0], int(key_parts[1])) if len(key_parts) == 2 and key_parts[1].isdigit() else None
            if position != expected_position:
                problems.append(f"baseline_labels_binding.{cohort_name}.{key}: row_mapping reference points at a different artifact row than the cohort key")
                continue
            artifact_row = rows.get(position)
            if artifact_row is None:
                problems.append(f"baseline_labels_binding.{cohort_name}.{key}: row_mapping reference absent from iteration-1 artifact")
                continue
            flat_fields = {
                "buggy_outcome": "baseline_buggy_outcome_verbatim",
                "fixed_outcome": "baseline_fixed_outcome_verbatim",
                "is_false_acceptance": "baseline_is_false_acceptance",
                "is_correct_behavior": "baseline_is_correct_behavior",
            }
            missing = [artifact_field for artifact_field in flat_fields.values() if artifact_field not in artifact_row]
            if missing:
                problems.append(f"baseline_labels_binding.{cohort_name}.{key}: iteration-1 artifact row lacks flat baseline fields {missing}")
                continue
            if "baseline_label" in artifact_row or "artifact_row_reference" in artifact_row:
                problems.append(f"baseline_labels_binding.{cohort_name}.{key}: invented nested baseline_label/artifact_row_reference shape is not the real iteration-1 artifact shape")
                continue
            frozen = labels.get(key) or {}
            for plan_field, artifact_field in flat_fields.items():
                if artifact_row.get(artifact_field) != frozen.get(plan_field):
                    problems.append(f"baseline_labels_binding.{cohort_name}.{key}: artifact row {artifact_field} diverges from frozen plan label")


def validate_witness_artifacts(report, plan, artifacts, problems: list, strict_real: bool = False) -> None:
    if not isinstance(report, dict):
        return
    digest = plan_digest(plan) if isinstance(plan, dict) else None
    for index, row in enumerate(report.get("rows", [])):
        if not isinstance(row, dict):
            continue
        base = f"report.rows[{index}]"
        vac = row.get("vacuity_control_evidence") or {}
        reference = None
        # the report row carries only a digest; the reference edge is supplied by
        # evidence_artifacts so bytes are independently retrievable by the consumer
        for artifact in row.get("evidence_artifacts") or []:
            if isinstance(artifact, dict) and artifact.get("sha256") == vac.get("artifact_digest"):
                reference = artifact.get("reference")
        item = artifacts.get(reference)
        if vac.get("artifact_digest") is None and vac.get("verdict") in {"unknown", "not_established"}:
            item = None
            document = None
        else:
            document = artifact_json(item, f"{base}.vacuity artifact", problems)
        if isinstance(document, dict):
            if document.get("schema") not in REPLAY_WITNESS_SCHEMAS:
                problems.append(f"{base}.vacuity artifact: schema mismatch")
            if document.get("schema") == REPLAY_WITNESS_SCHEMA_V1 and not isinstance(document.get("witness_raw_values"), dict):
                # canonical intent (producer-declared): witness_raw_values is conditional — required only when
                # witness extraction succeeded; honest absence requires not_established verdict plus verbatim reason
                if not (document.get("verdict") == "not_established" and isinstance(document.get("reason"), str) and document.get("reason")):
                    problems.append(f"{base}.vacuity artifact: v1 schema requires witness_raw_values object unless verdict is not_established with a verbatim reason")
            if document.get("verdict") != vac.get("verdict"):
                problems.append(f"{base}.vacuity artifact: artifact verdict does not match row claimed verdict")
            if document.get("boundary") != REPLAY_WITNESS_BOUNDARY:
                problems.append(f"{base}.vacuity artifact: boundary mismatch")
            if strict_real:
                if document.get("plan_digest") is None:
                    problems.append(f"{base}.vacuity artifact: real-shaped protocol requires plan_digest")
                elif document.get("plan_digest") != digest:
                    problems.append(f"{base}.vacuity artifact: declared plan_digest does not bind the frozen plan")
            elif document.get("plan_digest") is not None and document.get("plan_digest") != digest:
                problems.append(f"{base}.vacuity artifact: declared plan_digest does not bind the frozen plan")
        if item is not None and sha256_bytes(item["bytes"]) != vac.get("artifact_digest"):
            problems.append(f"{base}.vacuity artifact: sha256 mismatch")

        ret = row.get("baseline_witness_retention") or {}
        verdict = ret.get("verdict")
        if verdict == "not_evaluated":
            continue
        reference = None
        for artifact in row.get("evidence_artifacts") or []:
            if isinstance(artifact, dict) and artifact.get("sha256") == ret.get("artifact_digest"):
                reference = artifact.get("reference")
        item = artifacts.get(reference)
        document = artifact_json(item, f"{base}.retention artifact", problems)
        if isinstance(document, dict):
            if document.get("schema") != RETENTION_SCHEMA:
                problems.append(f"{base}.retention artifact: schema mismatch — direct vacuity injection or wrong artifact")
            if document.get("verdict") != verdict:
                problems.append(f"{base}.retention artifact: artifact verdict does not match row claimed verdict")
            if document.get("boundary") != RETENTION_BOUNDARY:
                problems.append(f"{base}.retention artifact: boundary mismatch")
            if document.get("witness_provenance_classification") != ret.get("witness_provenance_classification"):
                problems.append(f"{base}.retention artifact: provenance classification mismatch")
            row_key = row.get("cohort_key") or {}
            if document.get("defect_id") != row_key.get("id"):
                problems.append(f"{base}.retention artifact: defect_id does not match report row cohort defect id")
        if item is not None and sha256_bytes(item["bytes"]) != ret.get("artifact_digest"):
            problems.append(f"{base}.retention artifact: sha256 mismatch")


def validate_row_evidence_bytes(report, artifacts, problems: list) -> None:
    if not isinstance(report, dict):
        return
    for index, row in enumerate(report.get("rows", [])):
        if not isinstance(row, dict):
            continue
        for aindex, artifact in enumerate(row.get("evidence_artifacts") or []):
            if not isinstance(artifact, dict):
                continue
            reference = artifact.get("reference")
            item = artifacts.get(reference)
            label = f"report.rows[{index}].evidence_artifacts[{aindex}]"
            if item is None:
                problems.append(f"{label}: referenced bytes absent from bundle")
                continue
            if sha256_bytes(item["bytes"]) != artifact.get("sha256"):
                problems.append(f"{label}: sha256 mismatch against referenced bytes")


def enforce_bundle_declared_class_consistency(pin, plan, report, artifacts, problems: list) -> None:
    """Enforce consistency of the bundle's declared evidence class.

    Synthetic bundles must be synthetic everywhere. Real-shaped bundles must be
    declaration-only producer evidence everywhere structurally visible to the
    consumer; mixed synthetic internals are contradictions, not merely
    unverifiable producer claims. In real-shaped JSON artifacts the top-level
    `synthetic` key is prohibited entirely (rather than allowing false), so the
    evidence class has exactly one machine-readable source: the bundle/report
    declarations."""
    synthetic_fixture = pin.get("synthetic_fixture")
    provenance = (((plan or {}).get("candidate_generation") or {}).get("provenance") or {}) if isinstance(plan, dict) else {}

    def parse_json_artifact(reference, item):
        if not item["path"].endswith(".json"):
            return None
        parse_problems = []
        document = parse_strict(item["bytes"], f"artifact {reference}", parse_problems)
        problems.extend(parse_problems)
        return document

    if synthetic_fixture is True:
        if isinstance(report, dict) and report.get("synthetic") is not True:
            problems.append("report.synthetic: synthetic fixture cannot claim real measurement evidence")
        if provenance.get("class") != "synthetic":
            problems.append("candidate_generation.provenance.class: synthetic fixture must use explicit synthetic provenance, never real-looking provenance")
        for reference, item in artifacts.items():
            if not reference.startswith("synthetic://"):
                problems.append(f"artifact {reference}: synthetic fixture references must use explicit synthetic:// namespace")
            document = parse_json_artifact(reference, item)
            manifest_reference = (((plan or {}).get("candidate_generation") or {}).get("candidate_bytes") or {}).get("manifest_reference") if isinstance(plan, dict) else None
            schema_exact_manifest = reference == manifest_reference and isinstance(document, dict) and document.get("schema_version") == CANDIDATE_MANIFEST_SCHEMA
            if isinstance(document, dict) and not schema_exact_manifest and document.get("synthetic") is not True:
                problems.append(f"artifact {reference}: JSON artifact lacks explicit synthetic=true marker")
        return

    if synthetic_fixture is False:
        if isinstance(report, dict) and report.get("synthetic") is not False:
            problems.append("report.synthetic: real-shaped bundle requires explicit synthetic=false")
        if provenance.get("class") != "producer_declared":
            problems.append("candidate_generation.provenance.class: real-shaped bundle requires producer_declared candidate provenance")
        if provenance.get("trust_basis") != PRODUCER_DECLARED_TRUST_BASIS:
            problems.append("candidate_generation.provenance.trust_basis: real-shaped bundle requires exact declaration-only trust basis")
        for reference, item in artifacts.items():
            if reference.startswith("synthetic://"):
                problems.append(f"artifact {reference}: real-shaped bundle cannot use synthetic:// references")
            document = parse_json_artifact(reference, item)
            if isinstance(document, dict) and "synthetic" in document:
                problems.append(f"artifact {reference}: real-shaped JSON artifact must not contain a synthetic marker field")


def recheck(bundle: Path | None = None):
    bundle = bundle or DEFAULT_BUNDLE
    problems = []
    checks = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    pin, roles, artifacts, load_problems = load_bundle(bundle)
    before = len(problems)
    problems.extend(load_problems)
    check("bundle_manifest_and_bytes", len(problems) == before, "bundle manifest exactness, path safety, byte presence, and sha256 recomputation")

    plan = report = None
    if roles.get("plan"):
        plan = parse_strict(roles["plan"]["bytes"], "plan.json", problems)
    if roles.get("report"):
        report = parse_strict(roles["report"]["bytes"], "report.json", problems)
    check("strict_json_plan_report", isinstance(plan, dict) and isinstance(report, dict), "plan/report parse strictly as objects with duplicate keys, floats, and malformed JSON rejected")

    if isinstance(plan, dict):
        before = len(problems)
        validate_plan(plan, problems)
        check("plan_v2_schema_digest_cohorts_decision_table", len(problems) == before, "plan v2 exact schema, canonical digest, cohort denominators, visibility floor, and oracle-conformant decision table")
    if isinstance(report, dict):
        before = len(problems)
        validate_report_shape(report, problems)
        check("report_v1_schema_exact_keys_merged_scan", len(problems) == before, "report v1 exact schema, exact row/aggregation keys, outcome separation, and recursive merged-field scan")
    if isinstance(plan, dict) and isinstance(report, dict):
        before = len(problems)
        validate_cross(report, plan, problems)
        check("cross_plan_report_coverage_baseline_classification", len(problems) == before, "exact cohort coverage, frozen baseline/artifact-row verbatim binding, and classification re-application")
        before = len(problems)
        validate_candidate_chain(plan, report, artifacts, problems)
        validate_iteration1_bindings(plan, artifacts, problems)
        validate_witness_artifacts(report, plan, artifacts, problems, strict_real=isinstance(pin, dict) and pin.get("synthetic_fixture") is False)
        validate_row_evidence_bytes(report, artifacts, problems)
        check("artifact_bytes_digests_verdicts", len(problems) == before, "artifact reference bytes exist, sha256 recomputes, witness schemas/boundaries match, and artifact verdicts equal row verdicts")
        before = len(problems)
        if isinstance(pin, dict):
            enforce_bundle_declared_class_consistency(pin, plan, report, artifacts, problems)
        check("bundle_declared_class_consistency", len(problems) == before, "synthetic/real-shaped bundle declarations are internally consistent and neither masquerades as the other class")

    outcome = "verified" if not problems else "not_established"
    verification_scope = [
        "strict JSON and exact schema surfaces",
        "canonical plan digest and report-plan binding",
        "cohort coverage and denominators",
        "frozen baseline label/report row verbatim agreement",
        "machine decision-table oracle conformance and per-row classification re-application",
        "candidate manifest raw digest/length, entry coverage, per-candidate artifact digest/length, and policy-document digest binding",
        "executor/provenance/evidence-class coherence and real-protocol vacuity plan_digest strictness",
        "bundle artifact byte sha256 recomputation",
        "vacuity/retention artifact schema, boundary, defect relevance, and verdict agreement",
        "strict byte-backed verification even where producer schema permits bytes-absent unknown/not_established vacuity rows",
    ]
    result = {
        "schema": RESULT_SCHEMA,
        "outcome": outcome,
        "boundary": "independent consumer re-check of internal consistency, digest integrity, schema exactness, classification re-application, and artifact-byte verdict agreement only — never correctness, adequacy, approval, resolution, separation, detection, or semantic-equivalence evidence",
        "consumer_verified": verification_scope if outcome == "verified" else [],
        "consumer_verification_scope": verification_scope,
        "producer_declared_not_consumer_verified": [
            "candidate generation provenance, policy-document authority/authenticity, and declared visibility completeness",
            "held-out non-access and freeze-time process ordering",
            "executor binary existence/authenticity and solver/measurement outcomes unless separately re-executed with pinned binaries",
            "semantic appropriateness of vacuity, row-evidence, and candidate artifacts beyond schema, digest, defect, and row bindings",
            "semantic adequacy, correctness, approval, resolution, separation, detection, and semantic equivalence",
        ],
        "synthetic_fixture_boundary": "when bundle.synthetic_fixture is true, the bundle is explicitly synthetic machinery fixture evidence only and never real iteration-2 cohort evidence",
        "checks": checks,
        "problems": problems,
    }
    return result, 0 if outcome == "verified" else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="independent consumer re-check of iteration-2 v2 evidence bundles")
    parser.add_argument("bundle", nargs="?", type=Path, default=DEFAULT_BUNDLE)
    args = parser.parse_args()
    result, code = recheck(args.bundle)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
