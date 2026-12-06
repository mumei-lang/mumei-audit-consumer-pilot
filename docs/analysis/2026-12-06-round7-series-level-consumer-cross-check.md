# Round-7 series-level consumer cross-check

Date: 2026-12-06
Status: consumer documentation of independent structural recomputation; not a new measurement execution

## Boundary

This document records consumer-side recomputation from digest-pinned round-7 report bytes. It is an accounting cross-check only. It does not claim implementation correctness, specification adequacy, approval, measurement truth, semantic equivalence, copy intent, defect absence, resolution truth, lane reliability, productivity, or outcome quality. v0.7.4 readiness only.

## Inputs and byte pins

Source ref: `mumei-lang/mumei-demo@origin/devin/round7-report`, paths under `evidence/iteration2/round7/`.

| lane | cohort report | sha256 | bytes |
|---|---|---:|---:|
| protection | training | `44e4dd20c8ba355357c4763b5fef291ebb87fd0e3d484a8b30950a3b35b2bff0` | 51,983 |
| protection | held_out | `646ef49a6cea67ca72eb9fcdfbf037099d718dc80b3a9e441ae59b9b26769e26` | 4,528 |
| protection | auxiliary | `e7a2051105343f7f28082639933f790f99744b3a89848b85d740d10f3a8a605e` | 2,671 |
| naturalistic | training | `a0a898cda3bb2749c7ff3aed72323a5cf506362d0ac20b45915b2329b9b9b030` | 53,857 |
| naturalistic | confirmatory | `febc542924cc13811a367401c7e082401f27092cabe807758eca7481a8e01275` | 18,427 |
| naturalistic | held_out | `f4ff1bd92c528381e445e13d443f979b77fea37512699d052884e4b0148366e3` | 20,234 |
| naturalistic | auxiliary | `b0e0c663f34a2b3d732fcbe62b740a212e2628eb64951f3cd351a58191a9a0d3` | 28,247 |

## Independent row-count recomputation

Rows were counted directly from the report JSON `rows` arrays. Classification and baseline witness retention values were counted from row fields, not from producer prose.

| lane | measured rows | false_acceptance_resolution | correct_behavior_retained | not_resolved | not_established | witness retained/excluded/unknown |
|---|---:|---:|---:|---:|---:|---:|
| protection | 29 | 12 | 2 | 11 | 4 | 24 / 5 / 0 |
| naturalistic | 60 | 8 | 32 | 15 | 5 | 55 / 5 / 0 |

These counts match the lane-section totals structurally parsed from the unified measurement report during consumer replay adaptation. Copy-tier counts here mean the syntactic classification/retention fields above only; they are not copy-intent or semantic-equivalence judgments.

## Refusal-rate cross-check

From the merged series index/generation accounting:

| lane | adopted rows | generation_refused rows | frozen rows | refusal rate |
|---|---:|---:|---:|---:|
| protection | 29 | 58 | 87 | 0.6666666666666666 |
| naturalistic | 60 | 27 | 87 | 0.3103448275862069 |

The measured row counts above exactly equal adopted row counts. No row-level cross-lane pairing was performed.

## Four primary endpoint cross-check

The endpoint labels below are cohort-level accounting contrasts only. Row-level pairing remains prohibited.

| endpoint | consumer recomputation basis | cross-check result |
|---|---|---|
| protection semantic-copy support endpoint | protection measured-row classifications and witness retention counts are present with exact denominators | SUPPORTED as a pre-registered accounting endpoint; not a correctness claim |
| naturalistic semantic-copy support endpoint | naturalistic measured-row classifications and witness retention counts are present with exact denominators | SUPPORTED as a pre-registered accounting endpoint; not a correctness claim |
| alpha-renamed zero endpoint | no alpha-renamed positive count is present in the recomputed row classifications | FALSIFIED AT ZERO under the pre-registered zero-denominator rule |
| resolution contrast endpoint | protection false_acceptance_resolution 12/29 versus naturalistic 8/60; correct_behavior_retained 2/29 versus 32/60 | directionally reproduces the cohort-level contrast; inferential meaning is outside this document |

## Limitations

- This document does not re-execute candidate generation or semantic judgment.
- Candidate artifact bytes and row-evidence bytes were not rehashed here; this is a series-level report-byte cross-check.
- The contrast is descriptive cohort-level accounting. It is not a causal, correctness, quality, or copy-intent conclusion.
