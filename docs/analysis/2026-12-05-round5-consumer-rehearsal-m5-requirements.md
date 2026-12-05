# Round-5 consumer rehearsal: M5 exemplar-copy-shaped tier requirements

Date: 2026-12-05
Status: consumer readiness rehearsal and validator requirements; no M5 consumer implementation is included

## Boundary

This document is measurement-input closure and consumer-readiness evidence only. It never claims correctness, adequacy, approval, learning, strengthening, copying, defect absence, live defect detection, resolution, separation, or semantic equivalence. `exemplar-copy-shaped` is a producer-pinned measurement classification, not a semantic judgment about intent or correctness.

## Rehearsal inputs

Round-5 pre-registration is [mumei-demo#686](https://github.com/mumei-lang/mumei-demo/issues/686). The relevant producer machinery is:

- R2 guidance revision: [mumei-demo#687](https://github.com/mumei-lang/mumei-demo/pull/687), merged; new guidance sha256 `d25208ce63039da0efb0799ca72436b6d012b8a4c51d675826cb4238720fbbd8`
- M5 copy-tier machinery: [mumei-demo#688](https://github.com/mumei-lang/mumei-demo/pull/688), still draft at rehearsal time; pinned tier order is `baseline-copy-byte-identical` → `baseline-copy-normalized` → `exemplar-copy-shaped` → `other`

The consumer rehearsal target was the existing round-4 bundle under `evidence/iteration2-real-bundles/round4/`, treated only as a schema/input-closure proxy. Round-4 candidates were generated before the R2 exemplar existed, so no round-4 tier distribution would measure the R2 intervention.

## Existing round-4 consumer verification status

| lane | round-4 status | relevance to round-5 |
|---|---|---|
| measurement replay stage0 input closure | verified | reusable if round-5 preserves v1 bundle/sidecar shapes |
| stage1 decision-table reapplication | verified | reusable for existing classification rows, not M5 |
| stage2 deterministic row fields | verified | reusable if witness/row-evidence shape is unchanged |
| stage3 deterministic artifact replay | verified | reusable if report aggregation shape is unchanged |
| exact executor transcript replay | not established for 2/34 rows | unchanged boundary; not evidence of correctness or defect detection |

## M5 input-closure inventory on the round-4 bundle

The M5 machinery input row shape is `id`, `run`, `candidate_ensures`, `baseline_case_ensures`, and `reference_ensures`. A byte-for-byte rehearsal inventory of the round-4 bundle gives:

| input component | rows available in round-4 bundle | consumer closure assessment |
|---|---:|---|
| measured rows | 34/34 | exact measured denominator after seven model-refused rows are excluded |
| candidate ensures | 34/34 | present in digest-pinned candidate artifacts |
| baseline case ensures | 34/34 | present in `inputs/benchmark.json` for the same `(id,run)` |
| reference fixed `.mm` digest | 34/34 | present as metadata pin `reference_fixed_mm_sha256` |
| first-class `reference_ensures` artifact | 0/34 | missing input closure for consumer-independent M5 re-check |

Conclusion: the round-4 bundle is sufficient to inventory M5 inputs but not sufficient for consumer-independent M5 measurement. The missing piece is not the digest pin; it is a digest-bound, first-class extraction artifact or equivalent reference-byte closure plus a versioned extraction rule.

## Required round-5 producer artifacts

Before consumer implementation begins after round-5 pre-registration/machinery finalization, the round-5 bundle should carry a first-class copy-tier input artifact with at least:

1. exact schema/version, strict JSON, no duplicate keys;
2. one row per measured candidate row, exactly covering adopted rows and excluding generation-refused rows from the measured denominator;
3. for each row: `id`, `run`, `candidate_ensures`, `baseline_case_ensures`, `reference_ensures`;
4. digest bindings back to candidate bytes, benchmark case bytes or row identity, reference fixed `.mm` bytes, and the extraction rule revision;
5. guidance digest binding (`d25208ce…` for the R2 machinery) and the verbatim exemplar identifier tuple `nwritten`/`srclen`/`bufsize` or a versioned reference to the pinned decision table;
6. producer revision and compatibility-profile identifier;
7. explicit boundary that tier assignment is a syntactic measurement classification, never intent/correctness/semantic-copy proof.

## Required consumer validator behavior

A future consumer validator should independently re-check, fail-closed:

- exact row coverage and disjoint refused-row accounting;
- strict JSON and exact keys, including nested rows;
- recomputation of candidate/benchmark/reference byte digests where bytes are present;
- correspondence between `reference_ensures` and the digest-pinned reference fixed `.mm` bytes through a versioned extraction rule — never accepting an unbound producer-declared string;
- decision-table order and mutual exclusivity: byte-identical baseline copy first, normalized baseline copy second, exemplar-shaped third, other last;
- exemplar identifier/arithmetic matching only when absent from the specimen's own reference ensures;
- recomputed counts and per-row tier correspondence;
- compatibility registration for the round-5 producer revision and guidance digest before scoring.

## Consumer implementation deferral

No consumer M5 implementation is included here because round-5 machinery is still being finalized and the pre-registration protocol requires machinery merge plus revision pinning before measurement. Implementing consumer logic before that pin would create a compatibility risk and could launder draft machinery into verified evidence. The correct next step after the machinery revision pin is a small consumer validator PR using the requirements above, with positive and negative fixtures.
