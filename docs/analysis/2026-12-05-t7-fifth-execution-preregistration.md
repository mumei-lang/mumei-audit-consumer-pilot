# T7 fifth execution pre-registration draft

Date: 2026-12-05
Status: finalized before fifth execution; execution authorized by orchestrator instruction received 2026-12-06 JST

## Boundary

This is a pre-registration草案 for a future fifth T7 consumer execution. It does not execute the journey, read future scoring evidence, or claim correctness, adequacy, approval, productivity, detection, resolution, separation, semantic equivalence, adoption success, defect absence, or operational reliability. Round-5 and round-6 outcome artifacts are excluded.

## Finalization for fifth execution

Finalized at 2026-12-05T16:08:00Z before execution-start recording, periodic triggering, consumer-journey evidence reading, or scoring. The separate execution authorization has been received. No criteria, artifacts, or procedures are changed after this finalization except occurrence-time capture.

## Execution hold

Execution must not start until a separate explicit execution instruction is received. Before execution, this draft must be finalized in a commit that precedes both evidence reading and scoring. If any material criterion, artifact, or procedure changes after that commit, the execution is invalid unless a superseding pre-registration is committed before evidence reading.

## Planned journey

Target journey: payment-ledger starter-template adoption/review re-execution, using the same C1-C7 criteria as the fourth execution unless the execution instruction explicitly narrows scope.

Planned actor model: automation-assisted consumer execution. No independent human reviewer partition is present unless a separately registered human participant joins before execution. Without that participant, C2 remains structurally `not-measurable`.

## Criteria and non-criteria

Criteria retain their existing meanings:

- C1 gate readability;
- C2 independent human reviewer partition;
- C3 candidate-list/disposition consistency;
- C4 post-adoption verification;
- C5 periodic re-verification;
- C6 friction/time capture;
- C7 suppression governance.

Non-criteria remain excluded: zero findings, all-candidate adoption, semantic equivalence, defect absence, speed, productivity, correctness, adequacy, approval, resolution, separation, or outcome quality.

## Noise-gate integration

Before any criterion may be marked `established`, construct a criterion-specific input for `scripts/validate_adoption_noise_gate.py` using the fourth-execution rules, with the following freshness tightening:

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
8. periodic workflow-run metadata with exact run id, workflow name/path, created/updated timestamps, conclusion, and URL, captured through the workflow-specific run list or an exact run-id API response;
9. periodic artifact bytes and digest index;
10. periodic freshness validation output and capture record;
11. suppression governance record or explicit absence;
12. reviewer-time events/closeout;
13. structured friction log, including dispatch permission failure or fallback latency when present;
14. per-artifact sha256/byte-count manifest;
15. noise-gate input JSON and validator output JSON for every criterion;
16. capture log recording automation assistance and actor-role provenance.

## Pre-registered fail-closed conditions

- reading outcome/scoring evidence before the finalized pre-registration commit;
- starting execution without a separate explicit execution instruction;
- artifact digest or byte-count mismatch;
- stale artifact represented as fresh;
- use of a periodic run created before `execution_started_at` as C5 freshness evidence;
- use of trigger intent, dispatch acceptance, or a pending run as a substitute for a completed successful verification run;
- bypassing workflow-dispatch permissions or using an unreviewed direct push solely to manufacture freshness;
- missing candidate-list/disposition count consistency evidence silently ignored;
- independent human review inferred from automation wrapper metadata;
- speed, lower elapsed time, lack of friction, zero findings, or adoption volume used as success;
- semantic equivalence/correctness/approval/outcome-quality vocabulary introduced into scoring;
- round-5 or round-6 outcome artifacts used as input before explicit authorization.

## Fixture decision

Use the current payment-ledger re-execution journey and record pre-existing adoption state as friction. Constructing a clean fixture solely to make the journey look fresh would misrepresent adoption evidence.

## Open implementation choice

The preferred path is workflow dispatch. If permission failure recurs, the recommended execution plan is to create the nonce-trigger change in a small reviewed PR before the main execution evidence is scored. This preserves transparency and avoids permission bypass, at the cost of review latency. If that latency prevents a fresh completed run before scoring, the honest result is C5 `not-established`.
