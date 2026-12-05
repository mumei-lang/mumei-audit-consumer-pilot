# Refusal-aware exact coverage — consumer validation design

Date: 2026-12-05
Scope: analysis only. This document does not implement producer or consumer schema changes. It designs the future consumer validation response to the refusal-aware exact-coverage amendment registered in [mumei-demo#621, commitment 2](https://github.com/mumei-lang/mumei-demo/issues/621). Final wire names, schema versions, and exact field placement must be checked against the machinery revision when that machinery merges; this document fixes validation semantics and fail-closed boundaries, not speculative exact JSON key names.

## Registered producer-side semantics

The round-2 amendment keeps exact coverage fail-closed over all 29 corpus rows while extending row accounting to exactly two generation outcomes:

- `adopted`: a valid candidate was produced.
- `generation_refused`: the model used the verbatim `FAIL` escape hatch, with refusal evidence retained.

`generation_refused` is distinct from `not_established`. It is excluded from correct-behavior-retention and regression denominators and reported as an independent statistic. Rows are not retried within the round. The motivating interpretation — that refusals may be informative evidence about over-strengthening pressure — is a producer-side hypothesis, never something the consumer can verify.

## Current consumer breaking points

The current consumers implement pre-refusal exact shapes:

1. Candidate manifests contain only candidate pins: `cohort_key`, artifact reference, sha256, and byte count.
2. Generation `row_artifact_chain` entries always require prompt, draft, and candidate references/digests.
3. Measurement report rows always require candidate artifact pins, post-replacement outcomes, vacuity evidence, retention evidence, and one of the six frozen measurement classifications.
4. Cohort/report coverage is exact over plan rows, but every report row is implicitly an adopted/measured row.
5. Aggregation currently checks total rows and distinct defects, with no refusal accounting.
6. Compatibility registry entries select the current v1 bundle/profile pair. Any additive exact-key schema change under the same schema version is indistinguishable from corruption to the existing validators.

Consequently, a conforming refusal-aware bundle cannot pass the current consumers, and must not be made to pass by weakening exact-key validation.

## Non-negotiable consumer invariants

These invariants should remain true regardless of the final producer wire format:

1. Exact coverage is over the frozen plan's full cohort-key set. Every row is accounted exactly once as `adopted` or `generation_refused` across the candidate manifest, generation evidence, and measurement reporting projections.
2. Unknown generation outcome categories fail closed. There is no fallback category and no coercion.
3. Duplicate cohort keys fail closed, including duplicates split across categories.
4. Category-specific required evidence is mandatory, and category-inconsistent evidence is forbidden.
5. All references to prompt bytes, raw model output bytes, refusal evidence bytes, rejection records, candidate bytes, and report evidence artifacts strictly resolve to digest-pinned bundle bytes where the schema declares them as evidence.
6. Digests are recomputed from bytes. A digest field never verifies merely because it has the right shape.
7. `generation_refused` is never treated as `not_established`, operational failure, parse failure, provider failure, guard rejection, correctness, adequacy, detection, separation, resolution, or semantic-equivalence evidence.
8. Refusal rows are mechanically excluded from correct-behavior-retention and regression denominators. They remain in exact row coverage and refusal-rate denominators.
9. The consumer validates recorded-event integrity and arithmetic only. It does not validate model intent, honesty, actual refusal causality, absence of retries, access completeness, or the producer's clustering hypothesis.
10. Unknown producer revisions and schema/profile mismatches remain fail-closed through the explicit compatibility registry.

## Recommended producer shape for validatable evidence

The machinery may choose different key names, but the consumer needs the following machine-checkable structure.

### Candidate manifest accounting

The candidate manifest should become a full row-accounting artifact, not only a list of adopted candidate pins. Each entry needs:

- `cohort_key`;
- a generation outcome/category field with exactly `adopted` or `generation_refused`;
- for `adopted`: candidate artifact reference, sha256, and byte count;
- for `generation_refused`: refusal evidence reference/digest and rejection-record reference/digest;
- no candidate pin on a refused row and no refusal evidence on an adopted row.

Whether absent fields or explicit nulls are used is a schema decision, but the shape must be exact and uniform. The consumer should reject mixed entries. Canonical `FAIL` bytes may be identical across rows, so digest reuse across distinct refused rows is not by itself an error.

Shape-changing artifacts need explicit schema-version bumps. Reusing an existing schema version with a different exact-key shape would prevent revision-specific validation and should be treated as a producer schema-governance error, not absorbed through permissive consumer parsing.

### Generation evidence chain

For adopted rows, the existing prompt → draft → candidate digest chain remains necessary.

For refused rows, the chain needs prompt → raw model output (`FAIL`) → rejection record. If the existing draft field is defined as raw model output, then the draft digest should be exactly the refusal-output digest; duplicating the same bytes under two independent but inconsistent digests must fail. If the machinery introduces a separate raw-output field, that field becomes the authoritative raw bytes and the exact schema must say whether a draft field is absent or null.

The rejection record should machine-distinguish at least:

- model refusal through the escape hatch;
- parse/format failure;
- provider failure;
- guard/policy rejection.

Only the exact model-refusal category may support `generation_refused`. Parse, provider, and guard failures cannot be relabeled as refusals. Under the current two-category exact-coverage rule, their presence means the freeze/measurement cannot complete as a conforming bundle.

### Verbatim FAIL canonical form

The schema must define the exact byte representation of the escape hatch. The consumer should compare raw bytes, not approximate text. If the canonical bytes are `FAIL`, then trailing whitespace or explanatory prose is not a refusal under that schema. If the producer instead chooses `FAIL\n` or another canonical byte string, that exact string must be schema-fixed. Consumer validation must not infer intent from approximate matches.

### Measurement reporting

The preferred report model is exact full-cohort coverage with conditional row shape:

- adopted rows retain candidate pin, post-replacement outcomes, vacuity/retention evidence, and mechanical classification re-application;
- refused rows carry explicit generation-refusal outcome/evidence and have no candidate pin or post-replacement measurement outcomes;
- refusal is not an operational failure and does not use vacuity/retention failure vocabulary as a substitute.

The final machinery must make the category placement explicit and versioned. If `generation_refused` is added to the report classification vocabulary, the frozen decision table must include an exact rule for it and the consumer must reapply that rule mechanically. If it is instead a separate row outcome field, `classification` must have an exact not-applicable representation. Consumer validation should not accept both representations in one schema.

### Aggregation and denominator arithmetic

Aggregation should use integer counts and denominators, not floating-point rates. At minimum the consumer must be able to recompute:

- total plan rows per cohort;
- adopted row count;
- generation-refused row count;
- `adopted + generation_refused == total plan rows`;
- distinct refused defects;
- refusal count/rate as numerator and denominator integers if a rate is reported;
- correct-behavior measurable denominator excluding refused rows;
- regression denominator excluding refused rows;
- any false-acceptance denominator used by the report, also excluding rows with no adopted candidate.

Per-defect clustering statistics should be mechanically derived from row defect ids. Narrative interpretation of clusters remains outside consumer verification.

## Validation algorithm by lane

### Bundle and producer compatibility layer

1. Recompute all pinned file digests exactly as today.
2. Read `producer_reference.merge_commit` and select the compatibility entry before schema validation.
3. Require the bundle schema and lane validation profile recorded for that revision.
4. Treat a new-schema bundle under an old revision, or an old-schema bundle under a new revision, as a compatibility failure. Schema/version downgrade and upgrade both fail closed.
5. Keep round-1 and pre-refusal round-2 revisions pinned to the legacy exact profiles. Do not retroactively reinterpret their absent refusal fields as refusals.

Registry entries should carry explicit expected schema versions for the candidate manifest, generation evidence, measurement report, and bundle once those versions are known. The current registry already carries bundle schema and lane profiles; the implementation should extend that metadata rather than hard-code a second global moving expectation.

### Generation lane

1. Validate policy/frozen-plan binding as today.
2. Parse candidate manifest as full row accounting.
3. Build exact key projections from manifest entries, row chain entries, frozen plan cohort keys, and report row keys; require exact equality over the full frozen plan row set.
4. Enforce conditional entry shapes for adopted and refused rows.
5. Resolve and recompute prompt bytes for every row.
6. For adopted rows, resolve/recompute draft and candidate bytes and preserve all existing candidate semantic-shape checks.
7. For refused rows, resolve/recompute raw `FAIL` bytes and rejection-record bytes; verify exact canonical refusal bytes, rejection category, prompt/output digest linkage, and policy binding.
8. Reject cross-category contamination, unknown categories, missing rows, duplicate rows, unresolved references, and inconsistent digest chains.
9. Keep credential scanning structural and scoped exactly as in the current lane.

### Measurement lane

1. Preserve existing adopted-row measurement validation unchanged.
2. Enforce full row coverage according to the new report schema.
3. For refused rows, require the exact refusal category/evidence and forbid candidate/measurement fields that would imply a measurement occurred.
4. Reapply the frozen classification or outcome decision table mechanically, including the explicit refusal rule if the machinery places `generation_refused` in that table.
5. Recompute denominators from frozen baseline labels plus generation outcome, not from producer aggregate claims.
6. Confirm refused rows are absent from correct-behavior-retention and regression denominators and present in refusal statistics.
7. Keep wholesale invalidation semantics unchanged: a valid invalidation record still demotes the entire measurement; refusal accounting does not create partial salvage.

## Required negative-test matrix

Implementation should include at least these tests:

1. Unknown generation outcome category fails.
2. A plan row missing from manifest, generation chain, or report coverage fails.
3. Duplicate row keys fail, including one adopted and one refused duplicate.
4. Adopted row without candidate bytes/digest fails.
5. Adopted row carrying refusal evidence fails.
6. Refused row carrying candidate reference/digest fails.
7. Refused row missing refusal bytes or rejection record fails.
8. Refusal evidence digest mismatch fails.
9. Rejection-record digest mismatch fails.
10. Raw output bytes differ from the canonical exact `FAIL` representation.
11. Rejection category is parse failure, provider failure, or guard rejection while row claims `generation_refused`.
12. Prompt, raw output, and rejection-record digest linkage is inconsistent.
13. Refusal evidence reference is absent, unresolvable, or not an artifact-role reference.
14. Refused row is counted in correct-behavior-retention or regression denominators.
15. Refusal count, distinct-defect count, numerator, or denominator is misreported.
16. Refusal is represented as `not_established`, operational failure, vacuity failure, or retention failure.
17. A classification/outcome re-application mismatch fails.
18. Old schema under the new producer revision fails.
19. New schema under an old producer revision fails.
20. Unknown producer revision remains fail-closed.
21. Legacy round-1 fixture remains verified under its manufacturing revision.
22. Pre-refusal synthetic fixtures remain valid under their pinned pre-refusal revision, if retained.

## Honesty boundary

Even after this validation exists, `verified` means only that refusal-aware bundle bytes are internally consistent, exactly accounted, digest-bound, schema-conforming, and arithmetically consistent with the frozen plan. It does not establish that the model honestly intended refusal, that no retry pressure occurred, that refusal was caused by over-strengthening risk, that generation access logs are complete, that actor identities or timestamps are true, or that any candidate or refusal is semantically appropriate. It never establishes correctness, adequacy, approval, resolution, separation, detection, or semantic equivalence.

## Implementation phases after machinery stabilization

1. **Schema diff assessment**: inspect the merged machinery revision and record exact schema versions, key names, conditional null/absent rules, canonical `FAIL` bytes, rejection record schema, and aggregation fields.
2. **Registry metadata extension**: extend compatibility entries with the exact schema versions/profile needed for revision-specific validation; keep legacy entries immutable.
3. **Generation-lane implementation**: add conditional manifest/row-chain/refusal validation and negative-heavy tests using synthetic fixtures only.
4. **Measurement-lane implementation**: add conditional report-row and aggregation validation, denominator recomputation, and negative-heavy tests.
5. **Pin update**: after the final producer machinery revision is registered, update the current expected revision and synthetic fixture pins in a separate PR.
6. **Real-bundle acceptance**: when a real round-2 bundle exists, validate it as a new fixture without weakening historical round-1 validation.

No consumer implementation should start from guessed wire names. The first implementation input must be the merged producer schema/fixture diff.
