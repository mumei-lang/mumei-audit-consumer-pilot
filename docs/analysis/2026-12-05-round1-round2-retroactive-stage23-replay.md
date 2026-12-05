# Round-1/2 retroactive stage-2/3 replay

Date: 2026-12-05
Status: execution record and defect/missing-evidence classification

## Boundary

This is deterministic consumer replay evidence only. It does not claim implementation correctness, adequacy, approval, live defect detection, resolution, separation, or semantic equivalence.

## Inputs and execution

The current round-4-built validators were run against the persisted round-1 and round-2 bundles:

- `replay_iteration2_measurement_stage2.py --bundle <round bundle> --sidecar-root /nonexistent`
- `replay_iteration2_measurement_stage3.py --bundle <round bundle>`

Verbatim results are retained beside each bundle:

- round-1: `evidence/iteration2-real-bundles/round1/consumer_verification/measurement-replay-stage2-retroactive-result.json`, `measurement-replay-stage3-retroactive-result.json`
- round-2: `evidence/iteration2-real-bundles/round2/consumer_verification/measurement-replay-stage2-retroactive-result.json`, `measurement-replay-stage3-retroactive-result.json`

## Results

| round | stage 2 row-field replay | stage 3 deterministic artifact replay | classification |
|---|---|---|---|
| round-1 | `not_established` | `not_established` | missing sidecar evidence plus validator compatibility limitation |
| round-2 | `not_established` | `verified` | missing sidecar evidence only for stage 2 |

## Missing evidence versus defect

### Missing evidence

Neither round-1 nor round-2 has a complete replay sidecar in the persisted consumer evidence. Stage 2 therefore fails closed with `sidecar manifest: bytes absent` and absent baseline witness closure for every examined row. This is missing historical evidence, not a producer measurement defect and not a regression in the older measurement rows.

### Validator compatibility limitation

Round-1 stage 3 reports semantic reconstruction mismatches for all four report files, while the deterministic row reconstruction count is 26 and manifest reconstruction is exact. Round-1 is pre-refusal: its frozen report schema legitimately omits refusal-aware aggregation keys. The current stage-3 reconstruction path still composes refusal-aware report objects. Therefore the round-1 stage-3 mismatch is primarily a validator compatibility limitation analogous to the stage-1 issue already fixed by the pre-refusal compatibility profile, not established evidence of a round-1 artifact defect.

### Verified retroactive result

Round-2 stage 3 is `verified`: all four report files reconstruct byte-exactly, 20 rows reconstruct, 83 manifest access-log entries reconstruct exactly, and deterministic manifest fields match. This strengthens cross-round consistency for round-2 deterministic composition only.

## Follow-up

A narrow compatibility-profile fix for stage 3 would make round-1 stage 3 interpretable without rewriting historical evidence. Until that exists, round-1 stage-3 retroactive status must remain `not_established` rather than being reported as either pass or artifact defect.
