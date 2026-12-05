# Cross-version comparability analysis — iteration-2 rounds 1-4

Date: 2026-12-05
Status: consumer-side comparability boundary analysis

## Boundary

This document compares only mechanically visible evidence structure and reported row accounting. It does not claim implementation correctness, adequacy, approval, live defect detection, resolution, separation, or semantic equivalence. Reported classifications are producer measurement records even when their deterministic recomputation is consumer-verified.

## Measured-row accounting observed by the consumer

| round | measured rows | cohort split | refusal accounting |
|---|---:|---|---|
| round-1 | 26 | 3 training / 8 confirmatory / 6 held-out / 9 auxiliary | absent by frozen pre-refusal schema |
| round-2 | 20 | 6 / 3 / 5 / 6 | explicit; 9 model-refused rows outside measured denominators |
| round-3 | 26 | 9 / 5 / 5 / 7 | explicit; 5 model-refused rows outside measured denominators |
| round-4 | 34 | 18 / 5 / 4 / 7 | explicit; 7 model-refused rows outside measured denominators |

The totals are not directly comparable as a time series. The denominator changed because cohort composition changed and because refusal-aware accounting was introduced after round-1. Round-1's absence of `aggregation.generation_refused` is a versioned schema fact, not evidence that no refusal occurred.

## Version differences affecting comparability

1. **Cohort composition**: round-4 includes newly measured PL-B/PL-C rows and has a much larger training cohort. Any aggregate shift may reflect population change rather than machinery or model change.
2. **Refusal accounting**: round-1 is pre-refusal; rounds 2-4 carry exact sorted refusal lists. Cross-round comparisons must either restrict to adopted measured rows or use explicit versioned compatibility profiles. Treating round-1 as if it had zero refusals is invalid.
3. **Witness schema v0 to v1**: witness-field comparisons across schema versions are meaningful only after schema-aware normalization. Field presence, closure, or digest shape cannot be compared as raw JSON equality across versions.
4. **Packaging evolution**: rounds 1-2 lack the complete replay-sidecar closure demonstrated in round-3 and retained in round-4. Absence of replayability in older bundles is missing evidence, not automatically a measurement defect.
5. **Consumer validator evolution**: compatibility profiles now prevent false defects when round-1 legitimately omits refusal-aware keys. Conversely, older bundle replay failures must be classified as missing evidence, validator limitation, or artifact defect rather than silently mapped to producer measurement error.

## Comparability boundary

Comparable axes, with explicit caveats:

- exact artifact digests and byte counts within each round;
- whether consumer replay validators report `verified` or `not_established` for a fixed validator version;
- measured-row counts only when accompanied by cohort/refusal version context;
- presence or absence of replay sidecar closure;
- per-row identities that remain stable across rounds, but only as row-level lineage rather than distribution-level trend.

Not comparable without further normalization:

- raw outcome distributions across all four rounds as a single trend;
- refusal rates involving round-1;
- witness closure or retention fields across schema v0/v1 without normalization;
- aggregate improvement/regression claims caused by cohort composition changes;
- semantic quality, correctness, adequacy, or approval claims from any of the above.

## Consumer position

The honest comparison unit is a digest-pinned row lineage with explicit round/schema/cohort metadata, not the headline distribution. Future rounds should publish a machine-readable compatibility matrix identifying which report fields are comparable across which schema versions. Until then, cross-round narrative comparisons beyond the bounded axes above are not established.
