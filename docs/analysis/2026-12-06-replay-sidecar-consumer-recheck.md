# Replay sidecar consumer re-check

Date: 2026-12-06. Scope: independent structural evidence-chain consistency re-check of mumei-demo #758. No correctness, adequacy, defect-detection quality, approval, semantic-equivalence, or outcome-quality claim.

Machine artifact: `metrics/replay-sidecar-recheck/v0.json`.

Structural pins are consistent: round4 41 ports / 34 report rows, round5 41 / 31, round6 75 / 31; report rows are subsets of sidecar port keys; z3 and executor pins match the published manifests.

Two evidence boundaries are material:

1. Machine-readable reconstruction reports are not committed. Therefore the producer's reproduced/diverged replay counts (31/3, 28/3, 25/6) are **not independently byte-verifiable** from the published evidence.
2. TS03-D09 false-acceptance labels are supported by vendored measurement rows, but the TS01-D07/run2 narrative is not: round6 `report.held_out.json` records `buggy_outcome: inconclusive`, `fixed_outcome: inconclusive`, and `is_false_acceptance: false`, not a recorded false acceptance. This requires producer correction or clarification.

Unreached: executor rebuild, solver execution, witness regeneration semantics, live z3 behavior, and any adjudication of which executor behavior is correct.
