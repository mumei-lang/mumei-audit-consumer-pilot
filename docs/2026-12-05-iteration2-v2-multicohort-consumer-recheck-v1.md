# Iteration-2 multi-cohort evidence bundle consumer re-check v1

`recheck_iteration2_v2_evidence_v1.py` is a clean-break consumer path for bundle schema `mumei-audit-consumer-pilot.iteration2-v2-evidence-bundle/v1`. The v0 single-cohort lane remains as historical regression evidence and is not used as a compatibility layer.

The v1 pin supplies byte identity only. Roles are structural routing metadata: exactly one plan, zero to four report files, zero or one measurement manifest, zero or more invalidation records, and zero or more uniquely referenced artifact files. Report cohorts are never trusted from pin metadata; they are parsed from report bytes. Plan/report/manifest/record semantics are recomputed from bytes.

## Inspection order

The consumer first recomputes every pinned file sha256. It then validates the frozen v2 plan; an invalid plan stops the lane. Reports are collected next, with cohort uniqueness, membership in the frozen cohort vocabulary, and exact plan-digest binding. Invalidation records are scanned before manifest cross-validation. A shape-valid record that binds the frozen plan digest and quotes an exact frozen invalidation rule causes wholesale demotion: the final outcome is unconditionally `not_established`, no matter how internally consistent the cohort reports are. There is no cohort-level salvage or partial verified output.

The measurement manifest is optional at bundle-parse level because an aborted measurement must remain representable. Manifest absence is always measurement-incomplete and can never verify, but it does not prevent invalidation scanning or other internal-consistency checks. A completion manifest must match the frozen executor exactly, cannot bind a `synthetic_no_measurement` plan, must cover every measured cohort with a measurement-phase entry that strictly resolves to a candidate artifact for that same cohort; `all`-scope entries are strictly resolved when present but never count as cohort coverage, must exactly match the valid report-cohort set and the frozen plan cohort set, and must exactly declare the digest set of valid plan-bound invalidation records.

Access-log entries are strictly resolved. Every `artifact_reference` must resolve to an artifact-role reference in the bundle, and `artifact_sha256` must recompute from those bytes. Plan files, reports, scratch files, and any unreferenced bytes cannot satisfy access evidence. Access-log completeness and access-phase truth remain producer declarations: omissions are undetectable, and strict resolution validates only declared entries.

After manifest validation, the lane reuses the iteration-2 candidate-manifest, policy-document, iteration-1 baseline, frozen-label, classification, vacuity, retention, row-evidence, composition, and structural-measurability re-checks across every report. A defect in any one report contaminates the single final verdict. Per-cohort details are intentionally not exported as verdicts.

## Synthetic full-protocol fixture

`evidence/iteration2-v2-full-protocol-synthetic` contains one synthetic v2 plan, four cohort reports, one completion manifest, candidate manifest and candidate artifacts, a policy document, the iteration-1 baseline artifact, and required vacuity/retention/row-evidence artifacts. It uses the producer-declared/pinned-executor shape only so the completion-manifest path can be rehearsed. No real candidates, real measurement outcomes, or real bundles were generated or observed.

Evidence class is carried by the primary machine-readable boundaries: the bundle `synthetic_fixture` boolean and exact non-promotion boundary, every report's `synthetic` boolean, and the artifact reference scheme. A synthetic bundle requires `synthetic://` artifact references and `synthetic: true` reports. A JSON artifact may omit a `synthetic` key because producer artifact schemas do not define that marker; if the optional key is present it must be `true`. A real-shaped bundle keeps the stricter opposite boundary: no `synthetic://` references, `synthetic: false` reports, and no `synthetic` key in JSON artifacts. Per-artifact markers are therefore consistency guards only, never the primary evidence-class boundary.

The positive fixture verifies. Negative fixture derivatives cover missing and mismatched report cohorts, duplicate cohorts, manifest absence with valid wholesale invalidation, contradictory invalidation declarations, wrong triggers and wrong digest sets, pre-measurement held-out access variants, strict access-resolution failures, executor mismatch, synthetic-plan binding, candidate-chain contamination, evidence digest mismatch, cross-scheme artifact references, and inconsistent optional `synthetic` markers.

## Result boundary

The result schema is `mumei-audit-consumer-pilot.iteration2-v2-evidence-recheck/v1`. `verified` means only that the pinned bytes are internally consistent under independent consumer re-checking. It never means correctness, adequacy, approval, resolution, separation, detection, semantic equivalence, executor authenticity, actor identity, timestamp truth, access-log completeness, or semantic appropriateness of candidates/outcomes. When invalidation or any inconsistency exists, `consumer_verified` is empty and the only final outcome is `not_established`.
