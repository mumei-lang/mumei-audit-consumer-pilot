# Adoption noise modeling design — quantitative first edition

Date: 2026-12-05
Status: design only; no implementation or threshold enforcement yet

## Boundary

This document designs how to model noise in T7/adoption measurement. It does not claim correctness, adequacy, approval, productivity, live defect detection, defect absence, resolution, separation, semantic equivalence, or adoption success. Round-5 measurement outcomes are excluded.

## Observed quantitative noise evidence, rounds 1-4

These are empirical constraints for the first model, not general prevalence estimates:

| quantity | observed value | interpretation boundary |
|---|---:|---|
| measured rows | round-1 26, round-2 20, round-3 26, round-4 34 | denominator/cohort versions differ; not a trend |
| explicit model-refused rows | round-2 9/(20+9)=31.0%, round-3 5/(26+5)=16.1%, round-4 7/(34+7)=17.1% | refusal accounting is explicit only in rounds 2-4; round-1 cannot be compared |
| pinned-vs-altered z3 divergence | 29/34 rows = 85.3%; 37/68 variant transcript comparisons = 54.4% | environment sensitivity only, not correctness or defect detection |
| unset-loader soname fallback divergence | same 29/34 rows as explicit altered-z3; 68/68 variant transcripts equal to altered-z3 control | wrong-but-plausible runtime exposure |
| pre-fix round-4 exact replay mismatch | 2/34 rows = 5.9% | later classified as consumer transcript-normalization artifact, not executor/product defect |
| post-fix round-4 exact replay residual mismatch | 0/34 rows | compatibility of transcript normalization only, not verifier correctness |
| independent human-reviewer partition | 0 independent human partitions observed in automation-only T7 executions | human-judgment variability is unmeasured, not zero |

## Noise-factor model

Model each adoption/measurement observation as:

`observed = signal + environment_noise + normalization_noise + packaging_noise + population_noise + judgment_noise`

The terms are evidence classes, not semantic truth decomposition:

1. **Environment noise** — executor loader resolution, z3 bytes/version, OS/runtime closure, timeout/budget. Round-4 shows this can dominate transcript equality: 85.3% of rows diverged under altered z3.
2. **Normalization noise** — consumer/producer canonicalization differences for equivalent transcript envelopes. The pre-fix 2/34 round-4 mismatches were this class after the normalizer correction.
3. **Packaging/missing-evidence noise** — absent sidecars, stale bindings, digest/byte-count mismatch, schema-version incompatibility. Missing evidence must fail closed and must never be counted as a measurement defect.
4. **Population noise** — cohort composition, refusal denominator version, witness schema version, and newly introduced measurement rows. Round totals 26/20/26/34 are not comparable without cohort restriction.
5. **Human-judgment noise** — reviewer attention, interpretation, and decision variability. Automation-only executions cannot estimate this term.

## First threshold design

Thresholds are deliberately conservative and evidence-oriented. They are not statistical confidence claims.

### Hard fail-closed conditions — no noise tolerance

Treat as `not_established` regardless of magnitude:

- digest, byte-count, schema-key, duplicate-key, path-safety, or artifact-reference mismatch;
- absent executor/z3/input bytes required for exact replay;
- missing invocation contract where byte closure is claimed;
- consumer validator version unknown or compatibility profile absent;
- evidence written after the scoring decision without pre-registration.

### Environment-noise gate

A replay comparison can contribute to an `established` transcript-compatibility judgement only when:

1. pinned executor bytes, z3 bytes, input bytes, argv, cwd, timeout, and loader environment are closed;
2. a negative control or documented sensitivity boundary exists for the environment class;
3. mismatches are classified structurally before interpretation.

Initial quantitative rule: if a row mismatch occurs only under an unpinned/altered runtime but disappears under the digest-pinned runtime, classify it as environment sensitivity and exclude it from producer-defect or regression counts. Round-4 motivates this rule because altered z3 changed 29/34 rows.

### Normalization-noise gate

Before counting exact-replay disagreement, classify residual diffs as:

- `semantic-outcome-difference`;
- `transcript-payload-difference`;
- `envelope-or-budget-difference`;
- consumer normalization artifact.

Initial quantitative rule: isolated low-count mismatch clusters at or below the observed pre-fix artifact scale (2/34 = 5.9%) must trigger normalization audit before they can be treated as measurement signal. Passing that audit does not prove semantic equivalence; it only removes a known artifact class.

### Population-noise gate

Cross-round comparisons require:

- same row identity set or explicit lineage join;
- same refusal-accounting version;
- same witness schema or schema-aware normalization;
- cohort-preserving denominators.

Initial quantitative rule: never compare raw round totals 26/20/26/34 as a trend. For refusal rates, compare only rounds 2-4 and carry exact denominators: 9/29, 5/31, 7/41.

### Human-judgment-noise gate

T7 C2-like judgements remain `not-measurable` in automation-only execution. A human-participant run must pre-register reviewer identity, independence boundary, decision rubric, and disagreement handling. Absence of observed variability is not evidence of zero variability.

## Proposed established/not-established decision rule

For any adoption criterion:

1. **established** only when required artifacts are digest-pinned, fresh for the execution, structurally valid, and pass applicable environment/normalization/population gates;
2. **not-established** when evidence exists but a gate is unresolved or the artifact measures only process convenience;
3. **not-measurable** when the measurement design lacks the required actor/partition (for example independent human review in automation-only execution);
4. never convert missing evidence into defect evidence, and never convert noise exclusion into semantic correctness.

## Required instrumentation

- record executor/z3/input digests and loader environment for every replay;
- persist normalization-classification results even when verified;
- publish machine-readable row lineage and cohort/refusal/schema versions;
- capture reviewer-time/friction artifacts with artifact references at section end;
- for future human-participant T7 runs, capture independent reviewer identity and rubric version without exposing secrets;
- report excluded noise rows separately from measured denominators.

## Open work

This first edition uses observed rounds 1-4 as constraints, not as statistically independent samples. No variance estimate, confidence interval, or productivity inference is justified yet. The next implementation step is a machine-readable noise-classification field in exact replay and T7 artifacts so exclusions are auditable rather than narrative.
