# Cross-round exact replay coverage — rounds 1-4

Date: 2026-12-05
Status: integrated consumer evidence review after exact-replay transcript normalization repair

## Boundary

This review covers exact rendered-input / raw-verifier-transcript replay compatibility only. It never claims verifier correctness, implementation correctness, adequacy, approval, live defect detection, resolution, separation, semantic equivalence, build provenance, or cross-platform determinism. Round-5 artifacts and outcomes are excluded.

## Unified coverage table

| round | measured rows in round accounting | exact replay evidence class | rows with exact replay established | exact replay verified rate | status |
|---|---:|---|---:|---:|---|
| round-1 | 26 | no complete original replay sidecar | 0 established | not established | missing evidence, not defect |
| round-2 | 20 | no complete original replay sidecar | 0 established | not established | missing evidence, not defect |
| round-3 | 26 | sidecar-v2 exact transcript replay | 26 | 100.0% | `verified` |
| round-4 | 34 | sidecar exact transcript replay after consumer normalization repair | 34 | 100.0% | `verified` |

The denominator for round-1/2 is shown only as round accounting context. It must not be read as 0% evidence quality or as a defect rate: exact replay was not executable because runtime/input closure was absent.

## Round-specific evidence reading

### Round-1

- Stage-2 retroactive replay remains `not_established` because complete sidecar bytes are absent.
- The additive partial diagnostic verifies 26/26 pinned port rows digest-only across 20 unique files.
- That diagnostic is explicitly `compatibility_reconstructed`, `original_exact_replay: false`, and `execution_performed: false`.
- Missing executor bytes, z3 runtime bytes, vacuity witness raw values, and complete invocation contract prevent exact replay.

### Round-2

- Stage-2 retroactive replay remains `not_established` because complete sidecar bytes are absent.
- The additive partial diagnostic verifies 29/29 pinned port rows digest-only across 22 unique files.
- It is likewise compatibility-reconstructed digest evidence, never original exact replay.

### Round-3

`evidence/iteration2-real-bundles/round3/consumer_verification/replay-sidecar-v2-result.json` records:

- outcome `verified`;
- 26 rows replayed;
- 0 rows failed;
- raw verifier transcript match on every row;
- rendered digest match on every row;
- digest closure: measured rows 26, exact port coverage, port digests match, replay-input digests match, witness-manifest digest match;
- executor sha256 `b2bc9b01808087994dac7b1642237d6a32d21aa291e4bfaabb4ce01c9f5bfe7f`;
- z3 runtime sha256 `a39c876972b15a059ebe005885e7cc419951cf17ce41a615585ce097cc2c1aa4`, version 4.14.1.

Because the stored comparison is raw transcript agreement and all rows matched, the consumer normalization repair does not change the round-3 coverage reading.

### Round-4

The historical exact replay artifact remains unchanged and recorded 32/34 rows. Additive post-repair evidence `exact-executor-replay-v1-result.json` records:

- outcome `verified`;
- 34 rows;
- 34 verified;
- zero mismatch details;
- zero problems;
- zero z3-unpinned entries.

This change is a consumer transcript-normalization compatibility repair. It does not rewrite history and does not establish semantic correctness.

## Interpretation rules

1. Exact replay coverage is an evidence-chain property, not a verdict on the measured code.
2. Round-1/2 absence of closure is missing evidence. It must not be counted as executor failure, producer measurement failure, or consumer defect.
3. Round-3/4 transcript equality is byte/transcript compatibility under pinned environments only.
4. Environment sensitivity remains separately quantified: altered z3 diverged in 29/34 round-4 rows, so exact replay claims are valid only under the pinned closure.
5. Normalization repairs must remain additive and versioned; historical artifacts must not be rewritten.

## Consequence for roadmap/evidence bookkeeping

The current cross-round state supports a simple honest statement: exact executor transcript replay is established for rounds 3-4 at 26/26 and 34/34 respectively, and remains not established for rounds 1-2 because complete original replay closure is absent. No broader correctness or measurement-quality conclusion follows.
