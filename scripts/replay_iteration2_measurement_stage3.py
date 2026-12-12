#!/usr/bin/env python3
"""Stage-3 deterministic composed-artifact replay for iteration-2 measurement."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import recheck_iteration2_v2_evidence as base
import replay_iteration2_measurement_stage01 as stage01

SCHEMA = "mumei-audit-consumer-pilot.iteration2-measurement-replay-stage3/v0"
MANIFEST_SCHEMA = "mumei-demo.iteration2-measurement-manifest/v0"
REPORT_SCHEMA = "mumei-demo.iteration2-measurement-report/v1"
EVALUATOR_IDENTITY = "evaluate_baseline_witness_retention.py@v0"
SCRIPT_IDENTITY = "measure_iteration2.py@v0"
COMPLETION = "measurement completion is declared for the cohorts_measured only; absence of this manifest means measurement is not complete and no outcomes are evidence"
PIN_DECLARATION = "binary identity is pinned by sha256 digest — the executing binary bytes are byte-identical to the pinned digest; anything else is a declaration"
TRUST_BOUNDARY = (
    "actor_identity, declared_timestamp, executor_identity declarations, and artifact_access_log completeness and access_phase declarations are producer declarations, "
    "not machine-verified; digest chains verify byte integrity only — never the truth of a declaration, the time, or the identity; access log omissions are undetectable; "
    "a measurement-phase declaration is honest only because pre-measurement access would be a self-defeating false declaration pinned in a permanent artifact"
)
BOUNDARY = (
    "stage3 deterministic composed-artifact replay only — row/report/access-log reconstruction, ordering, aggregation, "
    "digest binding, and exact compact-JSON byte reproduction from pinned inputs; actor/timestamp/executor provenance remain declarations; "
    "never correctness, adequacy, approval, verifier correctness, detection, resolution, separation, or semantic-equivalence evidence"
)


def compact(obj):
    return json.dumps(obj, sort_keys=True).encode()


def artifact_bytes(bundle, reference, label, problems):
    path = stage01.artifact_path(bundle, reference, label, problems)
    return path.read_bytes() if path is not None else None


def apply_compatibility_report_fields(report, plan_digest):
    lane = base.ROUND7_LANE_PLAN_DIGESTS.get(plan_digest)
    if lane is not None:
        report["lane"] = lane
    return report


def access_entry(reference, digest, scope):
    return {"access_phase": "measurement", "artifact_reference": reference, "artifact_sha256": digest, "cohort_scope": scope, "script_identity": SCRIPT_IDENTITY}


def replay_stage3(bundle: Path):
    problems: list[str] = []
    plan, plan_digest = stage01.load_plan(bundle, problems)
    stage01.load_reports(bundle, problems)
    if not isinstance(plan, dict):
        return {"schema": SCHEMA, "outcome": "not_established", "boundary": BOUNDARY, "problems": problems}, 1
    profile = stage01.compatibility_profile(plan_digest)
    table = ((plan.get("classification") or {}).get("decision_table"))
    base.validate_decision_table(table, problems)
    generation = plan.get("candidate_generation") or {}
    cand_manifest_ref = (generation.get("candidate_bytes") or {}).get("manifest_reference")
    cand_manifest_bytes = artifact_bytes(bundle, cand_manifest_ref, "candidate manifest", problems)
    cand_manifest = base.parse_strict(cand_manifest_bytes, "candidate manifest", problems) if cand_manifest_bytes else {}
    entries = {base.cohort_key(x.get("cohort_key")): x for x in (cand_manifest.get("entries") or []) if isinstance(x, dict)} if isinstance(cand_manifest, dict) else {}
    refused = set(generation.get("refused_rows") or [])
    reconstructed_reports = {}
    reconstructed_rows = 0
    log_entries = []
    if cand_manifest_bytes:
        log_entries.append(access_entry(cand_manifest_ref, base.sha256_bytes(cand_manifest_bytes), "all"))
    first_cohort = (plan.get("cohorts") or {}).get("training") or {}
    binding = first_cohort.get("baseline_labels_binding") or {}
    baseline_path = stage01.baseline_artifact_path(bundle, binding.get("artifact_reference"), binding.get("sha256"), plan_digest, "baseline labels binding", problems)
    baseline_bytes = baseline_path.read_bytes() if baseline_path is not None else None
    if baseline_bytes:
        log_entries.append(access_entry(binding["artifact_reference"], base.sha256_bytes(baseline_bytes), "all"))
    policy = generation.get("policy_document") or {}
    policy_bytes = artifact_bytes(bundle, policy.get("reference"), "policy document", problems)
    if policy_bytes:
        log_entries.append(access_entry(policy["reference"], base.sha256_bytes(policy_bytes), "all"))

    for cohort in base.COHORT_NAMES:
        cohort_doc = (plan.get("cohorts") or {}).get(cohort) or {}
        keys = [x for x in cohort_doc.get("keys") or [] if base.cohort_key(x) and base.cohort_key(x) not in refused]
        if not keys:
            continue
        rows_out = []
        labels = cohort_doc.get("baseline_labels") or {}
        row_mapping = (cohort_doc.get("baseline_labels_binding") or {}).get("row_mapping") or {}
        for keydoc in keys:
            key = base.cohort_key(keydoc)
            cid, run = keydoc["id"], keydoc["run"]
            label = f"{cohort}/{key}"
            entry = entries.get(key)
            if not isinstance(entry, dict):
                problems.append(f"{label}: candidate manifest entry absent")
                continue
            refs = {
                "vacuity": f"artifact://iteration2/vacuity/{cid}/run{run}",
                "retention": f"artifact://iteration2/retention/{cid}/run{run}",
                "row_evidence": f"artifact://iteration2/row-evidence/{cid}/run{run}",
            }
            datas = {}
            docs = {}
            for kind, ref in refs.items():
                data = artifact_bytes(bundle, ref, f"{label}.{kind}", problems)
                if data is None:
                    break
                datas[kind] = data
                docs[kind] = base.parse_strict(data, f"{label}.{kind}", problems)
            if len(datas) != 3 or not all(isinstance(docs.get(k), dict) for k in refs):
                continue
            cand_bytes = artifact_bytes(bundle, entry.get("artifact_reference"), f"{label}.candidate", problems)
            if cand_bytes is None:
                continue
            cand_digest = base.sha256_bytes(cand_bytes)
            if cand_digest != entry.get("sha256"):
                problems.append(f"{label}: candidate manifest digest mismatch")
            vacuity, retention, row_evidence = docs["vacuity"], docs["retention"], docs["row_evidence"]
            digests = {k: base.sha256_bytes(v) for k, v in datas.items()}
            post_buggy, fail_buggy = stage01.transcript_position(row_evidence.get("buggy_verify_raw") or {})
            post_fixed, fail_fixed = stage01.transcript_position(row_evidence.get("fixed_verify_raw") or {})
            operational = None
            if fail_buggy is not None:
                operational = f"buggy {fail_buggy}"
            elif fail_fixed is not None:
                operational = f"fixed {fail_fixed}"
            frozen = labels.get(key) or {}
            verdict = retention.get("verdict", "not_established")
            evaluated = verdict in {"retained", "excluded", "unknown", "not_established"}
            row = {
                "cohort_key": {"id": cid, "run": run},
                "baseline_label_reference": {
                    "buggy_outcome": frozen.get("buggy_outcome"), "fixed_outcome": frozen.get("fixed_outcome"),
                    "is_false_acceptance": bool(frozen.get("is_false_acceptance")), "is_correct_behavior": bool(frozen.get("is_correct_behavior")),
                    "artifact_row_reference": row_mapping.get(key, ""),
                },
                "post_replacement_buggy_outcome": post_buggy,
                "post_replacement_fixed_outcome": post_fixed,
                "operational_failure": operational,
                "vacuity_control_evidence": {
                    "verdict": vacuity.get("verdict", "not_established"), "artifact_schema": vacuity.get("schema"),
                    "artifact_digest": digests["vacuity"], "boundary": vacuity.get("boundary"),
                },
                "baseline_witness_retention": {
                    "verdict": verdict if evaluated else "not_evaluated",
                    "evaluator_identity": EVALUATOR_IDENTITY if evaluated else None,
                    "artifact_schema": retention.get("schema") if evaluated else None,
                    "artifact_digest": digests["retention"] if evaluated else None,
                    "witness_provenance_classification": retention.get("witness_provenance_classification"),
                    "not_evaluated_reason": None if evaluated else "retention artifact verdict outside the evaluated vocabulary",
                    **({"artifact_reason": retention.get("reason")} if profile.get("retention_reason_transcription") == "required_verbatim" else {}),
                },
                "classification": None,
                "evidence_artifacts": [
                    {"reference": refs["vacuity"], "sha256": digests["vacuity"]},
                    {"reference": refs["retention"], "sha256": digests["retention"]},
                    {"reference": refs["row_evidence"], "sha256": digests["row_evidence"]},
                ],
                "candidate_artifact": {"reference": entry.get("artifact_reference"), "sha256": cand_digest},
            }
            row["classification"] = base.reapply_classification(table, row) or "not_established"
            rows_out.append(row)
            reconstructed_rows += 1
            log_entries.append(access_entry(entry.get("artifact_reference"), cand_digest, cohort))
            for kind in ("vacuity", "retention", "row_evidence"):
                log_entries.append(access_entry(refs[kind], digests[kind], "all"))
        report = {
            "schema_version": REPORT_SCHEMA, "evaluation_plan_digest": plan_digest, "cohort": cohort, "rows": rows_out,
            "aggregation": {
                "rows_measured": len(rows_out), "distinct_defects": len({r["cohort_key"]["id"] for r in rows_out}),
                "cohort": cohort,
            },
            "synthetic": False,
        }
        if profile.get("generation_refused_accounting") == "required_exact_list":
            report["aggregation"]["generation_refused"] = sorted(refused & {base.cohort_key(x) for x in cohort_doc.get("keys") or []})
        reconstructed_reports[cohort] = apply_compatibility_report_fields(report, plan_digest)

    report_byte_mismatches = []
    report_semantic_mismatches = []
    for cohort, expected in reconstructed_reports.items():
        path = stage01.guarded_path(bundle, f"report.{cohort}.json", f"report.{cohort}.json", problems)
        actual_bytes = path.read_bytes() if path is not None and path.is_file() else None
        if actual_bytes is None:
            problems.append(f"report.{cohort}.json absent")
            continue
        if actual_bytes != compact(expected):
            report_byte_mismatches.append(cohort)
            actual = base.parse_strict(actual_bytes, f"report.{cohort}.json", problems)
            if actual != expected:
                report_semantic_mismatches.append(cohort)
                problems.append(f"report.{cohort}.json semantic reconstruction mismatch")
            else:
                problems.append(f"report.{cohort}.json byte serialization mismatch only")
    executor = plan.get("measurement_executor") or {}
    expected_manifest_deterministic = {
        "schema_version": MANIFEST_SCHEMA,
        "evaluation_plan_digest": plan_digest,
        "executor_identity": {
            "binary_version": executor.get("version"), "source_commit": executor.get("source_commit"), "binary_sha256": executor.get("binary_sha256"),
            "pin_status": "pinned", "pin_declaration": PIN_DECLARATION,
        },
        "cohorts_measured": list(reconstructed_reports),
        "artifact_access_log": log_entries,
        "invalidation_declaration": {"invalidation_occurred": False, "record_digests": []},
        "completion_declaration": COMPLETION,
        "trust_boundary": TRUST_BOUNDARY,
    }
    manifest_path = stage01.guarded_path(bundle, "measurement_manifest.json", "measurement_manifest", problems)
    manifest_bytes = manifest_path.read_bytes() if manifest_path is not None and manifest_path.is_file() else b""
    manifest = base.parse_strict(manifest_bytes, "measurement_manifest", problems) if manifest_bytes else {}
    deterministic_fields_match = isinstance(manifest, dict) and all(manifest.get(k) == v for k, v in expected_manifest_deterministic.items())
    if not deterministic_fields_match:
        problems.append("measurement_manifest deterministic fields/access-log reconstruction mismatch")
    access_log_match = isinstance(manifest, dict) and manifest.get("artifact_access_log") == log_entries
    actor_timestamp_excluded = isinstance(manifest, dict) and {"actor_identity", "declared_timestamp"} <= set(manifest)
    result = {
        "schema": SCHEMA,
        "outcome": "verified" if not problems else "not_established",
        "boundary": BOUNDARY,
        "evaluation_plan_digest": plan_digest,
        "compatibility_profile": profile,
        "rows_reconstructed": reconstructed_rows,
        "reports_reconstructed": len(reconstructed_reports),
        "report_byte_exact_matches": len(reconstructed_reports) - len(report_byte_mismatches),
        "report_semantic_mismatches": len(report_semantic_mismatches),
        "manifest_access_log_entries_reconstructed": len(log_entries),
        "manifest_access_log_exact_match": access_log_match,
        "manifest_deterministic_fields_exact_match": deterministic_fields_match,
        "actor_timestamp_policy": "compared as producer-declared metadata only; excluded from deterministic replay truth" if actor_timestamp_excluded else "metadata absent",
        "consumer_verification_scope": [
            "row object reconstruction from frozen labels, digest-pinned intermediates, transcripts, and decision table",
            "cohort report ordering/aggregation and compact-JSON byte reproduction",
            "measurement manifest deterministic fields and artifact access-log ordering/digest reconstruction",
        ],
        "producer_declared_not_consumer_verified": [
            "actor identity and declared timestamp",
            "executor build provenance/binary safety",
            "correctness/adequacy/approval/detection/resolution/separation/semantic equivalence",
        ],
        "problems": problems,
    }
    return result, 0 if not problems else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result, code = replay_stage3(args.bundle)
    text = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text)
    else:
        print(text, end="")
    return code


if __name__ == "__main__":
    sys.exit(main())
