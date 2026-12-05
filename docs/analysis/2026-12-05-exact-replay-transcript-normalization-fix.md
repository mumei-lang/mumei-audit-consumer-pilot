# Exact-replay transcript normalization fix

Date: 2026-12-05
Status: consumer-owned compatibility mapping implemented and round-4 evidence regenerated additively

## Boundary

This is exact transcript replay evidence only. It is never correctness, adequacy, approval, verifier correctness, live defect detection, resolution, separation, or semantic-equivalence evidence.

## Finding

The historical round-4 consumer replay helper (`exact-executor-replay-script.py`, retained unchanged as evidence) normalized transcripts differently from producer measurement:

- producer maps `status=failed` to `refuted` only when unverifiable/infra counts are zero and every error diagnostic message matches the refutation prefix vocabulary;
- producer distinguishes `failure_kind` as `unsupported`, `environment_failure`, `budget_exhausted`, or `inconclusive`;
- producer uses exact operational statuses such as `timeout`, `verifier startup failed (<type>)`, and `no-json (exit <rc>)`;
- the older consumer helper treated any failed status with error diagnostics as `refuted` and collapsed unsupported/input-error cases differently.

This was a consumer harness normalization mismatch class, not evidence of semantic verifier disagreement.

## Implemented fix

`scripts/replay_iteration2_exact_executor.py` now reimplements the producer-compatible normalization in consumer-owned code without importing or executing producer Python code. Residual mismatches, if any, are structurally classified as:

- `semantic-outcome-difference`
- `transcript-payload-difference`
- `envelope-or-budget-difference`

## Round-4 additive replay result

A digest-verified reconstruction of the round-4 sidecar byte closure was assembled from byte sources accepted only after sha256/byte-count equality with the round-4 sidecar manifest. The new replay result is additive evidence and does not rewrite the historical result:

- `evidence/iteration2-real-bundles/round4/consumer_verification/exact-executor-replay-v1-result.json`
- `evidence/iteration2-real-bundles/round4/consumer_verification/exact-executor-replay-v1-reconstruction-manifest.json`

Result: 34/34 rows verified, zero transcript mismatches, zero z3-unpinned entries. This supersedes the older 32/34 replay interpretation only with respect to consumer normalization compatibility. It does not rewrite the original artifact and does not claim correctness of the underlying verifier outputs.

## Validation

11 targeted tests cover proven/refuted/unsupported/environment/no-json normalization, diagnostic truncation and severity filtering, structural mismatch classes, and digest/result consistency of the committed round-4 evidence.
