# T7 fourth execution pre-registration draft

Date: 2026-12-05
Status: draft only — execution is explicitly deferred until post-round-5-closeout instruction

## Boundary

This is a pre-registration草案. It does not execute the consumer journey, score evidence, or claim correctness, adequacy, approval, productivity, detection, resolution, separation, semantic equivalence, or adoption success. Round-5 outcome artifacts are excluded.

## Execution hold

No T7 fourth execution may begin until all of the following are true:

1. round-5 closeout instruction explicitly authorizes it;
2. this draft is converted into an immutable pre-registration commit before any scoring evidence is read;
3. the scoring criteria and noise-gate input construction are fixed before execution;
4. raw artifacts are captured at occurrence time.

## Planned journey

Target journey: payment-ledger starter-template adoption/review re-execution using the same C1-C7 criteria as prior T7 executions, unless a round-5-closeout instruction explicitly narrows the scope.

Planned actor model: automation-assisted consumer execution. Independent human reviewer partition is not claimed. Therefore any criterion requiring independent human judgment must remain `not-measurable` unless a separately registered human participant joins.

## Criteria to score

Use the existing T7 criteria labels without changing their meaning:

- C1 gate readability;
- C2 independent human reviewer partition;
- C3 candidate-list/disposition consistency;
- C4 post-adoption verification;
- C5 periodic re-verification;
- C6 friction/time capture;
- C7 suppression governance.

Non-criteria remain excluded: zero findings, all-candidate adoption, semantic equivalence, defect absence, speed, productivity, correctness, adequacy, approval, resolution, or separation.

## Noise-gate integration

Before any criterion may be marked `established`, construct an input for `scripts/validate_adoption_noise_gate.py` with these rules:

- `artifact_freshness`: true only when the artifact is created or revalidated during the fourth execution and digest-pinned before scoring;
- `hard_failures`: every schema, digest, byte-count, path-safety, or artifact-reference failure;
- `environment.pinned_inputs_closed` / `pinned_runtime_closed`: true only for executor-dependent evidence with complete byte/runtime closure;
- `environment.negative_control_available`: true only when the relevant negative-control evidence is digest-referenced;
- `normalization.audited`: true only when transcript/evidence normalization classification has been performed for executor-dependent replay evidence;
- `population.*`: true only when comparison cohorts, refusal accounting, witness schema, and row lineage match or are not used;
- `actor_partition.independent_human_partition_required`: true for C2 and any judgment dependent on independent human review;
- `actor_partition.independent_human_partition_present`: false for automation-only execution.

Validator outcomes map conservatively:

- `established` permits criterion scoring to proceed; it does not itself establish the criterion;
- `not_established` forces the criterion to no stronger than `not-established`;
- `not-measurable` forces the criterion to `not-measurable`.

## Raw artifacts required at occurrence time

1. gate-reading record;
2. fresh candidate-list artifact;
3. disposition record;
4. adoption manifest;
5. post-adoption verification outputs;
6. periodic-lane evidence reference or absence record;
7. suppression governance record or explicit absence;
8. reviewer-time events/closeout;
9. structured friction log;
10. per-artifact sha256/byte-count manifest;
11. noise-gate input JSON and validator output JSON;
12. capture log recording automation assistance and actor-role provenance.

## Pre-registered fail-closed conditions

- reading outcome/scoring evidence before the pre-registration commit;
- artifact digest or byte-count mismatch;
- stale artifact represented as fresh;
- missing candidate-list/disposition count consistency evidence silently ignored;
- independent human review inferred from automation wrapper metadata;
- speed or lower elapsed time used as success;
- semantic equivalence/correctness/approval vocabulary introduced into scoring;
- round-5 outcome artifacts used as input before explicit authorization.

## Open decision before execution

The exact candidate fixture reset policy remains open. Recommended default: use the current payment-ledger re-execution journey and record pre-existing adoption state as friction, because constructing a clean fixture solely to make the journey look fresh would misrepresent adoption evidence.
