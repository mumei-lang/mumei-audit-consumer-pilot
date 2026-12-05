# B5 instrumentation scoping

Date: 2026-12-05
Status: docs-first structural investigation only; implementation prohibited

## Boundary

This document scopes instrumentation points for the measurement pipeline, including batching machinery associated with the T2/B4 work stream. It does not implement instrumentation or claim correctness, adequacy, approval, measurement quality, detection, resolution, separation, semantic equivalence, productivity, or outcome quality.

## Instrumentation objective

B5 should make pipeline behavior observable without changing measurement meaning. Instrumentation must answer: what input bytes entered, what machinery version transformed them, what rows were skipped/refused/measured, what resources/time were consumed, what artifacts were emitted, and where evidence capture was missing. It must not infer quality from operational smoothness.

## Candidate pipeline spans

| span | observable events | minimum evidence fields |
|---|---|---|
| freeze/pre-registration | dependency digest verification, plan finalization, stop-point result | exact digests, commit/ref, timestamps, outcome |
| generation/batching intake | batch formation, row partitioning, lane/cohort identity | batch id, row ids, lane/cohort, input digests |
| model invocation | single attempt start/end, refusal/adoption classification, rate-limit/infrastructure error class | row key, attempt ordinal, model/decode pins, non-secret error class |
| candidate persistence | artifact write, digest/byte computation, manifest linkage | artifact reference, sha256, byte count |
| verification/measurement | executor/z3 start/end, outcome class, timeout/resource use | row key, executor/z3 pins, outcome, duration capture quality |
| vacuity/retention/sidecar packaging | witness capture, coverage closure, missing artifact detection | sidecar key, digest, coverage state |
| report composition | row inclusion/exclusion, lane/cohort separation, composed-table generation | row key, denominator, label, evidence reference |
| consumer re-check | download/recompute/validation result | artifact digest, validator version, outcome/problems |
| supersession/correction | correction creation and reason | prior/new digest pair, reason, timestamp |

## Structural requirements

1. instrumentation is additive and evidence-bearing, not control-flow hidden state;
2. every event has occurrence time or an explicit capture-quality flag;
3. duration precision limitations are recorded rather than smoothed;
4. secrets and credential-shaped values are never emitted;
5. batch ids are stable and joinable to row ids but never replace row-level evidence;
6. batching must not pool unlike lanes/cohorts unless pre-registered;
7. missing instrumentation is `not_established`, not success;
8. validator/fixture coverage must include backfill, missing event, ordering inversion, duplicate row, lane mixing, digest mismatch, and secret-shaped output rejection.

## Recommended first slice

Define a versioned JSONL event envelope: `schema`, `event_id`, `span`, `occurred_at`, `captured_at`, `capture_quality`, `row_key` optional, `batch_id` optional, `artifact_references`, `outcome`, `friction`, `boundary`. Begin with generation/batching intake, model invocation, candidate persistence, and sidecar packaging; these spans cover the highest-volume round-7 risk without changing measurement semantics.

## Non-goals

Do not use instrumentation completeness, low latency, low refusal rate, or absence of friction as evidence of correctness, adequacy, approval, semantic equivalence, generation quality, defect absence, productivity, or outcome quality.
