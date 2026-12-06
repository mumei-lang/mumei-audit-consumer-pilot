# Replay sidecar consumer re-check

Date: 2026-12-06. Scope: independent structural evidence-chain and replay-count re-check of mumei-demo #758 plus correction PR #769. No correctness, adequacy, defect-detection quality, approval, semantic-equivalence, or outcome-quality claim.

Machine artifact: `metrics/replay-sidecar-recheck/v0.json`.

## Digest pins

| artifact | sha256 | bytes |
|---|---:|---:|
| `metrics/replay-sidecar-recheck/v0.json` | `8892f7fdb0d4489bea18c70cf45484d2d051b9b769a911e6578a60f4ec865f39` | 8128 |
| `evidence/replay-sidecar-recheck/PINNED_SOURCE.json` | `34e508fdada08f276d17f2885911288433f6f81ed0b9c3463c1e216e8ec1e48f` | 2044 |
| reconstruction `MANIFEST.json` | `e1e9faa853c0021b5100014aacd3337719dfab30e91e6025458c493d34d63df1` | 1217 |
| round4 replay report | `a3d6f844d400755fed0cd968b095b6cfbf62b0ec35566c5a4e9f4880b00f31df` | 44888 |
| round5 replay report | `dd3646b47ec034c732a17ced7c2d2c55da37abc8fc31d4713a7b80ed6370c23c` | 43550 |
| round6 replay report | `b6b5a009401a9ac92688ea02effd371b2f18607ef8301e0081764f41a16dad5b` | 66576 |

## Independent verification after #769

- Reconstruction reports are now committed and byte-pinned; all three vendored report files match `MANIFEST.json` sha256/byte-count pins.
- Replay row keys exactly match independently loaded measurement report rows for each round.
- Every reconstruction `expected` buggy/fixed pair matches the corresponding vendored measurement row bytes.
- Independently recomputed replay counts match the producer counts exactly: round4 31 reproduced / 3 diverged / 0 not_established; round5 28 / 3 / 0; round6 25 / 6 / 0.
- Coverage accounting is internally exact: unreplayed port rows are disclosed rather than silently dropped, and the disclosed absence list matches the independent set difference between sidecar ports and measurement report rows.
- z3 public-channel digest pins and executor pin/non-byte-identity disclosures are internally consistent. Closure remains `fail_closed` in all rounds.

## Correction verification

- TS03-D09 false-acceptance labels remain supported by vendored measurement rows, and the replay reports consistently show recorded buggy=`proven` with replay buggy=`refuted` across all TS03-D09 diverged rows.
- TS01-D07/run2 is not a recorded false acceptance. Vendored round6 bytes record buggy=`inconclusive`, fixed=`inconclusive`, `is_false_acceptance=false`. The reconstruction report marks it diverged because replay produced definite verdicts buggy=`refuted`, fixed=`proven`; this supports the producer's superseding correction that it is a not-established→definite refinement, not a non-reproduced false acceptance.
- The earlier consumer escalation is closed: machine-readable reports are now available and the TS01-D07 narrative correction is supported by independent byte comparison.

Unreached: executor rebuild, solver execution, witness regeneration semantics, live z3 behavior, adjudication of which executor behavior is correct, and any correctness/approval conclusion.
