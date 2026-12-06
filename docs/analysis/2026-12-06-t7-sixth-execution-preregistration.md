# T7 sixth execution pre-registration

Date: 2026-12-06
Status: finalized before sixth execution; execution authorized by orchestrator instruction received 2026-12-06 JST; execution not yet started

## Boundary

This pre-registration covers a longitudinal process replicate only. It does not execute the journey, read future scoring evidence, reopen fifth-execution closure, or claim correctness, adequacy, approval, productivity, detection, resolution, separation, semantic equivalence, adoption success, defect absence, lane reliability, or outcome quality. Round-5/6/7 outcome artifacts are excluded unless explicitly authorized for a separate measurement task.

## Authorization and timing gate

The orchestrator authorized a sixth execution in the weekly-lane observation week as a longitudinal replicate. The timing analysis remains binding unless explicitly overridden: execution may start only after the first weekly lane observation has been captured and structurally validated, and any capture-machinery defect found there is either fixed without changing the pre-registered T7 machinery or explicitly versioned as friction. If that condition fails, execution is deferred; deferral is not a T7 failure because closure does not depend on the sixth execution.

Execution must not start before this pre-registration is merged. The merge commit is the finalization ordering evidence. If any material criterion, artifact, machinery pin, or procedure changes afterward, the execution is invalid unless a superseding pre-registration is merged before evidence reading.

## Purpose and measurement generation

Purpose: second comparable longitudinal process replicate under the fifth-execution machinery generation. It is not a closure correction and not additional success evidence.

Measurement-generation label: `t7-fifth-machinery-generation`. Results may be compared with the fifth execution only as process metrics with exact numerator/denominator. If any pinned machinery changes before execution, label the run as a new measurement generation and do not silently pool it with fifth.

## Pinned machinery

| machinery | sha256 at pre-registration |
|---|---|
| `scripts/validate_adoption_noise_gate.py` | `bd418cea2483c9e1cca442d8f1897384930c8d19cfffb0ffffb8ceec1419882e` |
| `scripts/trigger_periodic_freshness.py` | `7fb22677803981ac52ac927091149479f51cbad81384b73f19e07911b1d81917` |
| `scripts/validate_periodic_freshness.py` | `612c0554949d4726c201e6967ec3e09a1485941866327255ecc9c41497460ff8` |
| `scripts/reviewer_time_log.py` | `b6d74630560db580347670407ef32aa0d6a91a340d29bb8afe54606e55f3a789` |
| `scripts/validate_suppression_governance.py` | `d3add8d73bc658ed650a75c6f3483376dcaa8f9a93f7b88d266bec87ed571663` |
| `scripts/migration_candidate_list.py` | `07398ad3979bc0af8b21e53a694beb91d51c5d20ed78c0c54bdb7f9893b39437` |

The weekly capture machinery is not part of the T7 scoring machinery. Weekly capture defects affect only the timing gate and friction versioning; they must not be reinterpreted as T7 adoption-process friction unless they directly alter the pre-registered T7 artifacts.

## Planned journey

Target journey: payment-ledger starter-template adoption/review re-execution, using the same C1-C7 criteria as the fifth execution. Existing adoption state is not reset to manufacture freshness; it is recorded as friction.

Planned actor model: automation-assisted consumer execution. No independent human reviewer partition is present unless a separately registered human participant joins before execution. Without that participant, C2 remains structurally `not-measurable`.

## Criteria and non-criteria

Criteria retain their existing meanings: C1 gate readability, C2 independent human reviewer partition, C3 candidate-list/disposition consistency, C4 post-adoption verification, C5 periodic re-verification, C6 friction/time capture, and C7 suppression governance.

Non-criteria remain excluded: zero findings, all-candidate adoption, semantic equivalence, defect absence, speed, productivity, correctness, adequacy, approval, resolution, separation, lane reliability, or outcome quality.

## Noise-gate integration

Before any criterion may be marked `established`, construct a criterion-specific input for `scripts/validate_adoption_noise_gate.py` using the fifth-execution rules, with the same freshness tightening:

- `artifact_freshness` may be true only when the artifact is created or revalidated at or after `execution_started_at` and digest-pinned before scoring;
- for C5, `artifact_freshness` may be true only after `scripts/validate_periodic_freshness.py` returns `verified` for a periodic run created at or after `execution_started_at`;
- a workflow run that predates execution is stale even if re-read, copied, checksummed, or otherwise re-captured during execution;
- a trigger attempt without a completed successful fresh run is insufficient;
- a workflow-dispatch permission failure is process friction, not evidence of lane success or failure.

Validator outcomes map conservatively as before: `established` merely permits scoring; `not_established` caps the criterion at not-established; `not-measurable` makes the criterion not-measurable.

## C5 freshness procedure required before scoring

1. Record `execution_started_at` before any consumer-journey evidence is read.
2. Immediately after gate reading, run `scripts/trigger_periodic_freshness.py`.
3. Prefer workflow dispatch: `gh workflow run mumei-post-adoption-periodic.yml --ref main`.
4. If dispatch is forbidden, do not bypass permissions. Use the transparent nonce fallback through `.mumei/periodic-freshness-trigger.json` and the normal reviewed PR path.
5. Wait for the triggered run to complete. Do not score C5 while it is pending.
6. Capture run metadata using the exact run id and download the periodic artifact bytes.
7. Run `scripts/validate_periodic_freshness.py` with `execution_started_at`, run metadata, and extracted artifact root; retain the validation output and capture record.
8. If the fallback cannot complete before scoring, C5 is `not-established`; do not treat the stale prior periodic artifact as fresh.
9. Only after a `verified` freshness result may the C5 noise-gate input set `artifact_freshness: true`; the noise gate still does not itself establish C5.

## Raw artifacts required at occurrence time

1. execution-start timestamp record;
2. gate-reading record;
3. fresh candidate-list artifact;
4. disposition record;
5. adoption manifest;
6. post-adoption verification outputs;
7. periodic trigger outcome, including whether dispatch or nonce fallback was used;
8. periodic workflow-run metadata with exact run id, workflow name/path, created/updated timestamps, conclusion, and URL;
9. periodic artifact bytes and digest index;
10. periodic freshness validation output and capture record;
11. suppression governance record or explicit absence;
12. reviewer-time events/closeout;
13. structured friction log, including dispatch permission failure, fallback latency, ordering deviation, or backfill when present;
14. per-artifact sha256/byte-count manifest;
15. noise-gate input JSON and validator output JSON for every criterion;
16. capture log recording automation assistance and actor-role provenance.

## Pre-registered fail-closed conditions

- reading outcome/scoring evidence before the finalization merge commit;
- starting execution before the weekly-observation timing gate is satisfied;
- artifact digest or byte-count mismatch;
- stale artifact represented as fresh;
- use of a periodic run created before `execution_started_at` as C5 freshness evidence;
- use of trigger intent, dispatch acceptance, or a pending run as a substitute for a completed successful verification run;
- bypassing workflow-dispatch permissions or using an unreviewed direct push solely to manufacture freshness;
- missing candidate-list/disposition count consistency evidence silently ignored;
- independent human review inferred from automation wrapper metadata;
- speed, lower elapsed time, lack of friction, zero findings, or adoption volume used as success;
- semantic equivalence/correctness/approval/outcome-quality vocabulary introduced into scoring;
- silent pooling with fifth despite a machinery change;
- round-5/6/7 outcome artifacts used as input before explicit authorization.

## Longitudinal measurements

Compare only process measurements: freshness trigger success/fallback incidence, fresh periodic artifact availability before scoring, ordering deviation count, reviewer-time backfill incidence, schema/vocabulary drift count, and missing provenance/friction count. No threshold or adoption-quality inference is pre-registered.
