# Round-6 semantic-copy tier consumer validator requirements

Date: 2026-12-05
Status: consumer preparation design; implementation waits for frozen producer machinery/schema

## Boundary

This document defines validation requirements for a future producer-side semantic-copy tier measurement. It does not inspect round-5 semantic outcomes, implement round-6 machinery, or claim copy intent, correctness, adequacy, approval, detection, resolution, separation, or semantic equivalence.

## Assumed producer surface to validate

The exact schema is not yet frozen. The consumer validator should assume only that producer artifacts may classify candidate/baseline/exemplar relationships into a small tier vocabulary similar to:

- `baseline-copy-byte-identical`
- `baseline-copy-normalized`
- `exemplar-copy-shaped`
- `other`
- explicit failure/refusal/direct-copy-prohibition outcomes where applicable

Any actual round-6 schema must be registered as a versioned compatibility profile before validation.

## Required artifact inputs

For each row, the validator needs digest-pinned bytes or digest-pinned references for:

1. candidate contract/spec text;
2. baseline contract/spec text;
3. exemplar/reference contract/spec text when exemplar comparison is claimed;
4. normalization rules and normalization-rule version;
5. producer tier assignment artifact;
6. generation refusal/direct-copy-prohibition artifact when present;
7. row identity, cohort, run, and round binding;
8. producer machinery revision and policy digest.

Missing bytes are missing evidence and fail closed; they are never semantic non-copy evidence.

## Validator requirements

### Structural validation

Fail closed on:

- duplicate JSON keys or exact-schema violations;
- unknown tier labels;
- missing row identity/cohort/run/round binding;
- digest/byte-count mismatch;
- artifact reference resolution failure;
- producer revision without a consumer compatibility entry;
- tier rows outside the adopted/refused coverage partition;
- overlapping adopted/refused/direct-copy-prohibited row sets unless the frozen schema explicitly defines a non-overlapping precedence rule.

### Independent transcription recomputation

Consumer recomputation must be able to compare:

- byte-identical equality over exact candidate/baseline bytes;
- normalized equality under a versioned consumer-owned implementation of the documented normalization rule;
- exemplar shape match under a versioned consumer-owned implementation of the documented shape rule;
- explicit negative space: unrelated or mutated inputs must not be classified into copy tiers.

The consumer may read producer rules as reference but must not import or execute producer measurement code for independent re-checking.

### Tier precedence and non-overlap

The validator must check a total deterministic precedence order. Current preparation assumption:

1. byte-identical;
2. normalized;
3. exemplar-shaped;
4. other/unresolved.

If multiple rules match, the artifact must either use the highest-priority tier or carry an explicit frozen tie-break rule. Silent overlap is invalid.

### Direct-copy prohibition outcomes

Round-6 is expected to add direct-copy prohibition. The consumer validator must distinguish:

- model/refusal outcome;
- policy/prohibition rejection before or after generation;
- infrastructure failure;
- measured adopted candidate.

These classes must not be collapsed. A direct-copy-prohibited row is a process/policy outcome, never evidence that the candidate semantically copies or does not copy.

### Semantic boundary enforcement

The result artifact must state that tiers are syntactic/evidence-chain classifications only. The validator must reject or flag any vocabulary that upgrades tier labels to:

- intent to copy;
- semantic equivalence;
- correctness;
- defect presence or absence;
- approval or production adequacy.

### Round/report integration

The validator must check:

- per-row tier counts recompute from digest-pinned rows;
- cohort totals recompute;
- five-run identities include run4/run5 where present;
- refusal/direct-copy-prohibition rows are outside measured tier denominators exactly as the frozen policy requires;
- report prose identifiers and counts match machine rows;
- historical rounds remain governed by their own profiles and are not retroactively rewritten.

## Minimum synthetic test matrix needed before real round-6 validation

At least these cases should exist before any real round-6 outcome is validated:

1. byte-identical positive;
2. normalized-only positive;
3. exemplar-shaped positive;
4. other negative;
5. overlapping tier precedence;
6. unknown tier rejection;
7. digest mismatch rejection;
8. missing exemplar bytes fail-closed;
9. direct-copy prohibition disjointness;
10. run4/run5 identity coverage;
11. mutated whitespace/comment normalization boundary;
12. exemplar identifier present but shape mismatch;
13. duplicate key/schema violation;
14. producer revision without compatibility entry;
15. report count/identifier mismatch.

## Implementation sequencing

1. Wait for producer schema/machinery freeze.
2. Write synthetic fixtures and consumer-owned normalization/shape implementations.
3. Register the exact producer revision and schema profile.
4. Validate synthetic positive/negative matrix.
5. Only then validate real round-6 artifacts, using additive evidence and preserving historical rounds.

## Conclusion

Consumer preparation should focus on a versioned, independently recomputed syntactic-tier validator with strict coverage accounting and explicit non-semantic boundaries. No round-6 readiness or correctness is established by this design.
