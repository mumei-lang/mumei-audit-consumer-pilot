"""iteration-2 evaluation-plan/report independent re-check tests — consumer
preparation machinery for the mumei-demo#576 merged surface. Synthetic
fixtures only — no real iteration-2 candidates or outcomes exist."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import iteration2_evaluation_independent as it2


def cohort(keys_spec):
    """keys_spec: list of (defect_id, run). Returns exact-shape cohort."""
    keys = [{"id": d, "run": r} for d, r in keys_spec]
    rendered = [f"{d}/run{r}" for d, r in keys_spec]
    distinct = len({d for d, _ in keys_spec})
    labels = {
        key: {
            "buggy_outcome": "proven",
            "fixed_outcome": "refuted",
            "is_false_acceptance": False,
            "is_correct_behavior": True,
        }
        for key in rendered
    }
    return {
        "keys": keys,
        "denominators": {"rows": len(keys), "distinct_defects": distinct},
        "baseline_labels": labels,
    }


def valid_plan():
    cand_bytes = b"synthetic candidate manifest bytes"
    import hashlib
    digest = hashlib.sha256(cand_bytes).hexdigest()
    plan = {
        "schema_version": "mumei-demo.iteration2-evaluation-plan/v1",
        "candidate_generation": {
            "policy_id": "policy-synthetic-v1",
            "candidate_bytes": {
                "manifest_digest": digest,
                "manifest_reference": "candidates/manifest.json",
                "byte_count": len(cand_bytes),
            },
            "provenance": {"generator": "synthetic-fixture"},
        },
        "cohorts": {
            "training": cohort([("TS01-D01", 1)]),
            "confirmatory": cohort([("TS02-D02", 1)]),
            "held_out": cohort([("TS03-D03", 1), ("TS03-D03", 2)]),
            "auxiliary": cohort([("TS04-D04", 1)]),
        },
        "classification": {
            "schema_version": "mumei-demo.iteration2-classification/v1",
            "decision_table": [
                {"classification": c, "when": f"frozen rule for {c}"}
                for c in sorted(it2.ALLOWED_CLASSIFICATIONS)
            ],
            "not_established_rules": ["control failure means not established"],
            "merged_outcome_fields_prohibited": ["buggy_outcome", "fixed_outcome", "outcome"],
        },
        "vacuity_control": {
            "procedure": "synthetic procedure",
            "failure_classification": "not_established",
            "resolution_promotion_prohibited": True,
            "direct_requires_witness": "synthetic witness procedure",
        },
        "digest_manifest": {
            "canonicalization": "json-utf8-sort-keys-compact-excluding-plan_digest",
            "plan_digest_algorithm": "sha256",
            "artifacts": [{"path": "candidates/manifest.json", "sha256": digest, "bytes": len(cand_bytes)}],
        },
        "negative_controls": [{"name": "control", "invariant": "must hold"}],
        "post_outcome_invalidation": {
            "conditions": ["any outcome observed before freeze"],
            "effect": "evaluation claim invalidated",
        },
    }
    plan["plan_digest"] = it2.plan_digest(plan)
    return plan


def valid_candidate():
    return {
        "schema_version": "mumei-demo.iteration2-candidate/v1",
        "atom": "example_fn",
        "params": [{"name": "x", "type": "i64"}],
        "types": {"x": "i64"},
        "struct_defs": [],
        "requires": "x > 0",
        "ensures": "result >= x",
        "provenance": {"source": "synthetic"},
        "policy_id": "policy-synthetic-v1",
    }


def valid_admission(candidate):
    return {
        "schema_version": "mumei-demo.iteration2-candidate-admission/v1",
        "valid": True,
        "problems": [],
        "candidate_digest": it2.sha256_json(candidate),
        "witness_diagnostic": {
            "status": "unknown",
            "basis": "not evaluated by the outcome-blind skeleton",
            "evidence_class": "caller_supplied_pre_execution_diagnostic_unverified",
            "claim_limit": "pre-execution domain diagnostic only",
        },
        "semantic_adequacy": "not_evaluated",
        "separation_capability": "not_claimed_even_if_witness_retained",
    }


# ---------- positive paths ----------

def test_valid_plan_passes():
    assert it2.validate_plan(valid_plan()) == []


def test_valid_report_binding_passes():
    plan = valid_plan()
    report = {"evaluation_plan_digest": it2.plan_digest(plan)}
    assert it2.validate_report_plan_binding(report, plan) == []


def test_valid_admission_record_passes():
    cand = valid_candidate()
    record = valid_admission(cand)
    assert it2.validate_admission_record(record, cand, "policy-synthetic-v1") == []


def test_canonical_digest_stable_and_excludes_embedded():
    plan = valid_plan()
    embedded = plan.pop("plan_digest")
    assert embedded == it2.plan_digest(plan)
    again = it2.plan_digest(plan)
    plan["plan_digest"] = again
    assert it2.plan_digest(plan) == again  # embedded digest excluded from its own input


# ---------- plan shape negatives ----------

def test_unknown_schema_version_fails():
    plan = valid_plan()
    plan["schema_version"] = "mumei-demo.iteration2-evaluation-plan/v2"
    assert it2.validate_plan(plan)


def test_extra_plan_key_fails():
    plan = valid_plan()
    plan["extra"] = 1
    assert it2.validate_plan(plan)


def test_missing_required_plan_key_fails():
    plan = valid_plan()
    del plan["vacuity_control"]
    assert it2.validate_plan(plan)


def test_stale_embedded_plan_digest_fails():
    plan = valid_plan()
    plan["negative_controls"] = [{"name": "c2", "invariant": "changed"}]
    assert any("plan_digest" in p for p in it2.validate_plan(plan))


def test_malformed_embedded_plan_digest_fails():
    plan = valid_plan()
    plan["plan_digest"] = "zzzz"
    assert it2.validate_plan(plan)


# ---------- cohort negatives ----------

def test_cohort_overlap_fails():
    plan = valid_plan()
    plan["cohorts"]["training"] = copy.deepcopy(plan["cohorts"]["held_out"])
    assert any("overlap" in p for p in it2.validate_plan(plan))


def test_empty_cohort_keys_fail():
    plan = valid_plan()
    plan["cohorts"]["auxiliary"]["keys"] = []
    plan["cohorts"]["auxiliary"]["denominators"] = {"rows": 0, "distinct_defects": 0}
    assert it2.validate_plan(plan)


def test_duplicate_key_within_cohort_fails():
    plan = valid_plan()
    plan["cohorts"]["training"]["keys"].append({"id": "TS01-D01", "run": 1})
    assert it2.validate_plan(plan)


def test_malformed_cohort_key_fails():
    plan = valid_plan()
    plan["cohorts"]["training"]["keys"][0]["id"] = "lowercase-d01"
    assert it2.validate_plan(plan)


def test_rows_denominator_mismatch_fails():
    plan = valid_plan()
    plan["cohorts"]["held_out"]["denominators"]["rows"] = 99
    assert any("rows" in p for p in it2.validate_plan(plan))


def test_distinct_defects_denominator_mismatch_fails():
    plan = valid_plan()
    plan["cohorts"]["held_out"]["denominators"]["distinct_defects"] = 2  # actually 1 defect, 2 runs
    assert any("distinct_defects" in p for p in it2.validate_plan(plan))


def test_baseline_labels_coverage_mismatch_fails():
    plan = valid_plan()
    del plan["cohorts"]["training"]["baseline_labels"]["TS01-D01/run1"]
    assert it2.validate_plan(plan)


def test_unknown_baseline_outcome_fails():
    plan = valid_plan()
    plan["cohorts"]["training"]["baseline_labels"]["TS01-D01/run1"]["buggy_outcome"] = "merged"
    assert it2.validate_plan(plan)


def test_non_boolean_baseline_flag_fails():
    plan = valid_plan()
    plan["cohorts"]["training"]["baseline_labels"]["TS01-D01/run1"]["is_false_acceptance"] = "true"
    assert it2.validate_plan(plan)


# ---------- classification negatives ----------

def test_incomplete_decision_table_fails():
    plan = valid_plan()
    plan["classification"]["decision_table"] = plan["classification"]["decision_table"][:-1]
    assert any("exactly once" in p for p in it2.validate_plan(plan))


def test_duplicate_classification_row_fails():
    plan = valid_plan()
    plan["classification"]["decision_table"].append({"classification": "regression", "when": "dup"})
    assert it2.validate_plan(plan)


def test_undefined_classification_fails():
    plan = valid_plan()
    plan["classification"]["decision_table"][0]["classification"] = "resolved"
    assert it2.validate_plan(plan)


def test_empty_not_established_rules_fail():
    plan = valid_plan()
    plan["classification"]["not_established_rules"] = []
    assert it2.validate_plan(plan)


def test_merged_outcome_prohibition_incomplete_fails():
    plan = valid_plan()
    plan["classification"]["merged_outcome_fields_prohibited"] = ["outcome"]
    assert it2.validate_plan(plan)


# ---------- vacuity negatives ----------

def test_control_failure_promoted_to_resolution_fails():
    plan = valid_plan()
    plan["vacuity_control"]["failure_classification"] = "false_acceptance_resolution"
    assert any("not_established" in p for p in it2.validate_plan(plan))


def test_resolution_promotion_allowed_fails():
    plan = valid_plan()
    plan["vacuity_control"]["resolution_promotion_prohibited"] = False
    assert it2.validate_plan(plan)


# ---------- merged outcome scan negatives ----------

def test_merged_outcome_field_anywhere_fails():
    plan = valid_plan()
    plan["negative_controls"][0]["outcome"] = "proven"
    assert any("merged outcome" in p for p in it2.validate_plan(plan))


def test_bare_buggy_outcome_outside_baseline_labels_fails():
    plan = valid_plan()
    plan["post_outcome_invalidation"]["buggy_outcome"] = "proven"
    assert any("outside baseline_labels" in p for p in it2.validate_plan(plan))


# ---------- digest manifest negatives ----------

def test_unsafe_artifact_path_fails():
    plan = valid_plan()
    plan["digest_manifest"]["artifacts"][0]["path"] = "../escape.json"
    assert it2.validate_plan(plan)


def test_duplicate_artifact_path_fails():
    plan = valid_plan()
    plan["digest_manifest"]["artifacts"].append(dict(plan["digest_manifest"]["artifacts"][0]))
    assert it2.validate_plan(plan)


def test_manifest_reference_missing_artifact_fails():
    plan = valid_plan()
    plan["candidate_generation"]["candidate_bytes"]["manifest_reference"] = "candidates/other.json"
    plan["plan_digest"] = it2.plan_digest({k: v for k, v in plan.items() if k != "plan_digest"})
    assert any("missing artifact" in p for p in it2.validate_plan(plan))


def test_candidate_bytes_digest_mismatch_fails():
    plan = valid_plan()
    plan["digest_manifest"]["artifacts"][0]["sha256"] = "0" * 64
    assert it2.validate_plan(plan)


def test_wrong_canonicalization_fails():
    plan = valid_plan()
    plan["digest_manifest"]["canonicalization"] = "json-pretty"
    assert it2.validate_plan(plan)


# ---------- report binding negatives ----------

def test_report_binding_mismatch_fails():
    plan = valid_plan()
    report = {"evaluation_plan_digest": "0" * 64}
    assert it2.validate_report_plan_binding(report, plan)


def test_report_binding_missing_fails():
    assert it2.validate_report_plan_binding({}, valid_plan())


def test_report_binding_reflects_plan_byte_changes():
    plan = valid_plan()
    report = {"evaluation_plan_digest": it2.plan_digest(plan)}
    plan["post_outcome_invalidation"]["effect"] = "tampered"
    assert it2.validate_report_plan_binding(report, plan)


# ---------- candidate negatives ----------

def test_candidate_unknown_field_fails():
    cand = valid_candidate()
    cand["extra"] = 1
    assert it2.validate_candidate(cand)


def test_candidate_missing_field_fails():
    cand = valid_candidate()
    del cand["requires"]
    assert it2.validate_candidate(cand)


def test_candidate_duplicate_param_fails():
    cand = valid_candidate()
    cand["params"].append({"name": "x", "type": "i64"})
    assert it2.validate_candidate(cand)


def test_candidate_types_coverage_mismatch_fails():
    cand = valid_candidate()
    cand["types"]["y"] = "i64"
    assert it2.validate_candidate(cand)


def test_candidate_types_verbatim_mismatch_fails():
    cand = valid_candidate()
    cand["types"]["x"] = "u64"
    assert it2.validate_candidate(cand)


def test_candidate_policy_mismatch_fails():
    cand = valid_candidate()
    assert it2.validate_candidate(cand, "different-policy")


def test_candidate_wrong_schema_fails():
    cand = valid_candidate()
    cand["schema_version"] = "mumei-demo.iteration2-candidate/v2"
    assert it2.validate_candidate(cand)


# ---------- admission record negatives ----------

def test_admission_digest_binding_broken_fails():
    cand = valid_candidate()
    record = valid_admission(cand)
    record["candidate_digest"] = "0" * 64
    assert any("digest" in p for p in it2.validate_admission_record(record, cand))


def test_admission_invalid_witness_status_fails():
    cand = valid_candidate()
    record = valid_admission(cand)
    record["witness_diagnostic"]["status"] = "proven"
    assert it2.validate_admission_record(record, cand)


def test_admission_witness_evidence_class_upgraded_fails():
    """The witness diagnostic must never be upgraded beyond caller-supplied
    unverified — even a retained witness is not requires-satisfiability or
    separation evidence."""
    cand = valid_candidate()
    record = valid_admission(cand)
    record["witness_diagnostic"]["status"] = "retained"
    record["witness_diagnostic"]["evidence_class"] = "verified_requires_satisfiability"
    assert it2.validate_admission_record(record, cand)


def test_admission_adequacy_claimed_fails():
    cand = valid_candidate()
    record = valid_admission(cand)
    record["semantic_adequacy"] = "adequate"
    assert it2.validate_admission_record(record, cand)


def test_admission_separation_claimed_fails():
    cand = valid_candidate()
    record = valid_admission(cand)
    record["separation_capability"] = "separates"
    assert it2.validate_admission_record(record, cand)


def test_admission_policy_binding_enforced():
    cand = valid_candidate()
    cand["policy_id"] = "other-policy"
    record = valid_admission(cand)
    record["candidate_digest"] = it2.sha256_json(cand)
    assert it2.validate_admission_record(record, cand, "policy-synthetic-v1")


# ---------- strict json ----------

def test_duplicate_json_keys_rejected(tmp_path):
    p = tmp_path / "dup.json"
    p.write_text('{"a": 1, "a": 2}')
    try:
        it2.load_json_strict(p)
        raise AssertionError("duplicate keys accepted")
    except ValueError:
        pass


def test_non_finite_json_rejected(tmp_path):
    p = tmp_path / "inf.json"
    p.write_text('{"a": NaN}')
    try:
        it2.load_json_strict(p)
        raise AssertionError("non-finite accepted")
    except ValueError:
        pass
