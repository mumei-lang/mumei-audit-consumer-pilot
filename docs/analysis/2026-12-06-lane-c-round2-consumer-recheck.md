# Lane C round 2 consumer re-check (2026-12-06)

Scope: independent consumer byte pinning, invocation accounting, cohort aggregation and disclosure checks for mumei-demo Lane C round 2 (#765/#767). This is finite structural evidence only. It is not measurement truth, implementation correctness, audit adequacy, statistical significance, approval, semantic equivalence, lane reliability, productivity, or outcome-quality evidence.

## Raw artifact digest pins

The complete vendored producer-byte pin list is `evidence/lane-c-round2-recheck/CONSUMER_PINLIST.sha256`:

- pin-list sha256: `a8fc922ad19811fb3239eb92f4cda26ea7dc5c24f1f38026e29c1ea649e273f7`
- pin-list bytes: 17968
- independent recomputation artifact `metrics/lane-c-round2-recheck/v0.json` sha256: `f8285d562d0c79c504fa00b6a3381055d5bce44e2ebe6599828df6b5da0e2953`

The pin list pins every vendored producer byte used here: round-2 coverage rows, baseline/round-1 exact input coverage rows, invocation logs, `run.json`, `summary.json`, `MANIFEST.sha256`, and the producer report. Round-2 coverage digests are also checked against the producer manifest; baseline/round-1 input bytes are checked against the exact sha256, byte count and git blob SHA recorded in `summary.json`.

## Independent results

- Completion: 21/21 specimens, 21 total invocations, every first attempt successful; stdout/stderr digest pins match.
- Cohort A, former not-measured: independently recomputed 20/54 round 2 vs 6/54 baseline.
- Cohort B, primary symmetric baseline comparison: independently recomputed 45/171 round 2 vs 12/171 baseline.
- Cohort C, round-1 headline cohort: independently recomputed 25/117 in both rounds; detected defect IDs are exactly equal per specimen.
- Cohort C′ disclosed in the report: independently recomputed 25/122 in both rounds.
- Cohort D, whole round-2 corpus without comparison partner: independently recomputed 45/176.
- Report disclosure: headline values, C/C′ denominator distinction, single-run variance caveat, raw false-alarm caveat, and the #765 merge patch digest are present.

## Boundaries and non-claims

The consumer re-check does not re-run the LLM and does not prove that the producer invoked the model as recorded. The invocation logs are producer-recorded bytes whose internal digest closure is verified. Extraction-gap internals and per-finding adjudication are not independently replayed here. The fixed false-alarm counts remain raw/unreviewed and are not treated as comparable to adjudicated baseline counts.
