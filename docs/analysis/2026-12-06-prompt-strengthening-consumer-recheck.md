# Prompt-strengthening / multiround consumer re-check (2026-12-06)

Scope: independent byte pinning, benchmark row aggregation, negative-control comparison and producer-report consistency checks for mumei-demo #766/#768. This is finite structural evidence only, never measurement truth, implementation correctness, semantic equivalence, causal adequacy, approval, productivity, or outcome-quality evidence.

## Raw artifact digest pins

Complete vendored producer-byte pin list: `evidence/prompt-strengthening-recheck/CONSUMER_PINLIST.sha256`

- pin-list sha256: `d93d8e2f3131984e0b2e173cddfb7025184d36f00e445e3ac3385d1018d065cd`
- independent recomputation artifact `metrics/prompt-strengthening-recheck/v0.json` sha256: `a1ff7b609554b90031ce6d0bcd81db7dbd6dd4d9ddd3b87826957d36e9ddece0`

23/23 documented artifact digest pins match exactly, including the historical three-run baseline bytes, both single-round strengthened artifacts, and all 20 multiround artifacts.

## Independently recomputed results

Single round:

- baseline false acceptance `[4,4,3]`/71 and both_right `[54,55,49]` match.
- canonical final-config run: false acceptance `4/71`, both_right `51`; disclosed first run: `2/71`, both_right `53`.
- no strengthened-run false-acceptance ID is outside the baseline union.
- TS03-D09 carries `percent >= 0 && percent <= 100` in the canonical run and remains false acceptance; SOL03-D02 has `requires: true` and remains false acceptance.

Multiround replication:

- arm A false acceptance `[2,4,5,4,4]`, arm B `[1,1,3,2,3]`; paired differences `[1,3,2,2,1]`, mean `1.8`.
- Python `random.Random(0)` resampling reproduces the reported percentile interval `[1.2,2.4]`; both_right regression independently rounds to `2.6`, so the pre-registered guardrail is broken.
- first-run arm A rows match, but arm B does **not** fully match the report.

## Producer-report inconsistencies preserved honestly

1. First-run `round1-armB`: the producer report says false acceptance `2/71`; the pinned bytes independently count `3/71` (`PY03-D05`, `SOL03-D02`, `TS03-D09`). This also makes the reported first-run paired difference/mean/interval not byte-consistent for round 1, although the replication run is byte-consistent.
2. Baseline evidence-surviving false acceptance is not independently byte-verifiable: the pinned baseline runs predate `domain_evidence` fields. The strengthened-run value `1/71` is byte-verifiable, but the baseline mean `0.67/71` remains producer-derived unless separate evidence is supplied.

These are evidence/report consistency findings, not claims about which measurement outcome is true.
