# Retroactive stage-0/1 applicability to round-1 and round-2

Date: 2026-12-05
Status: consumer analysis; no correctness, adequacy, approval, detection, resolution, separation, verifier-correctness, or semantic-equivalence claim

## Question

Can the round-3 stage-0 closure inventory validator and stage-1 decision-table replay validator be applied retroactively to round-1 and round-2 bundles?

## Method

The existing consumer-owned validators were run locally against the persisted bundles without modifying producer artifacts:

```text
validate_stage0(bundle, sidecar_root=None)
replay_stage1(bundle)
```

No sidecar bytes exist for round-1/round-2, so byte closure is expected to remain `missing_evidence`. That absence is not negative measurement evidence.

## Observed results

| bundle | stage-0 bundle closure | stage-0 sidecar closure | stage-1 rows | stage-1 outcome | blocking difference |
|---|---|---|---:|---|---|
| round-1 | `verified`, problems 0 | `not_established`, missing evidence | 26/26 matched | `not_established` | pre-refusal aggregation shape |
| round-2 | `verified`, problems 0 | `not_established`, missing evidence | 20/20 matched | `verified`, problems 0 | none for bundle-local stage 1 |
| round-3 control | `verified`, problems 0 | `not_established` without bytes; `verified` with sidecar v2 bytes | 26/26 matched | `verified`, problems 0 | none |

The important positive result is that round-2 stage-1 already passes exactly: all 20 measured rows reapplied and matched under the consumer decision-table implementation. Round-1 also reapplied and matched all 26 rows, but four report-level `aggregation.generation_refused` comparisons fail because round-1 predates refusal-aware generation accounting.

## Interpretation

### Round-2

Round-2 is directly suitable for retroactive stage-1 application. It has:

- complete generation evidence;
- refusal-aware plan/report accounting;
- vacuity, retention, and row-evidence artifacts for every measured row;
- the same machine-readable decision table shape as round-3;
- 20/20 classification matches.

This strengthens cross-round consistency mechanically: the same consumer decision-table implementation validates both round-2 and round-3 producer rows without producer-code execution.

Round-2 stage-0 bundle closure is also already `verified`. Missing replay sidecar bytes only prevent executor/input byte closure; they do not invalidate the bundle-local result.

### Round-1

Round-1 is structurally close but not fully compatible with the current refusal-aware validator. The mismatch is narrow and explained:

- intermediate artifact schemas are the same v0 shapes;
- all 26 rows reapply and match;
- bundle inventory closure validates;
- reports lack the later exact `generation_refused` accounting expected by the validator.

This should be treated as a **schema/generation-accounting migration difference**, not as a measurement defect and not as a classification mismatch. A retroactive round-1 lane should either:

1. implement an explicit versioned compatibility profile that treats refusal accounting as absent-by-design for the pre-refusal round; or
2. regenerate a migration artifact that adds exact empty/refusal accounting derived from the round-1 frozen plan, clearly marked as derived metadata rather than original producer bytes.

Option 1 is preferable because it preserves original evidence without rewriting history.

## Recommendation

Adopt a versioned retroactive matrix:

| lane | round-1 | round-2 | round-3 |
|---|---|---|---|
| stage-0 bundle inventory | yes, with pre-refusal compatibility profile | yes | yes |
| stage-0 sidecar byte closure | missing evidence unless bytes supplied | missing evidence unless bytes supplied | verified with sidecar v2 bytes |
| stage-1 decision-table replay | yes after compatibility profiling; row-level logic already matches | yes, already verified | yes, already verified |
| cross-round aggregate comparison | useful after version annotations | useful now | useful now |

The round-1 compatibility profile must be explicit and revision-pinned. It must not silently ignore aggregation mismatches in later rounds.

## Boundary

Retroactive validation establishes only mechanical consistency of digest-pinned artifacts, coverage accounting, transcript extraction, evaluator-artifact transcription, and decision-table application. It does not establish correctness or adequacy of the measurement machinery, correctness of the verifier, live defect detection, resolution, separation, approval, semantic equivalence, actor authenticity, or build provenance.
