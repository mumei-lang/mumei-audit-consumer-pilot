# Clean journey fixtures scoping

Date: 2026-12-05
Status: docs-first design input only; implementation prohibited

## Boundary

This document scopes fixtures for a clean consumer journey: all applicable criteria established with no procedural deviations. It does not implement fixtures or claim correctness, adequacy, approval, adoption quality, productivity, detection, resolution, separation, semantic equivalence, lane reliability, or outcome quality.

## Clean-path definition

A clean journey is a process-shape fixture, not a success oracle. Minimum shape:

1. pre-registration finalized before execution start;
2. execution-start record created immediately after finalization;
3. freshness trigger occurs in the pre-registered order and produces a completed fresh artifact before scoring;
4. C1/C3/C4/C5/C6/C7 established under the pinned noise gates;
5. C2 remains not-measurable unless a real independent human-reviewer partition exists;
6. no ordering deviation, reviewer-time backfill, trigger fallback, preexisting adoption state, missing provenance, or vocabulary drift;
7. supersession records are absent because no correction was needed.

A deviation-free synthetic clean path is not evidence that real adoption happened cleanly.

## Candidate fixture corpus

| fixture component | source | purpose | boundary |
|---|---|---|---|
| finalized pre-registration record | synthetic or digest-pinned real public analysis | ordering fixture | does not validate criterion quality |
| execution-start record | synthetic/real capture shape | occurrence-time ordering | process evidence only |
| periodic freshness trigger outcome | synthetic success plus real 403/fallback negative cases | freshness admissibility | not periodic-lane correctness |
| freshness validation output | real validator output shape | C5 gate fixture | validation structure only |
| noise-gate inputs/results | synthetic matrix | established/not-established/not-measurable classification | not outcome quality |
| reviewer-time log | synthetic occurrence-time sequence | capture fidelity | not productivity |
| friction log | empty clean fixture plus non-empty regression fixtures | deviation detection | absence is not proof of quality |
| artifact digest index | exact references to all fixture bytes | byte closure | identity only |
| analysis/report excerpt | synthetic composed report | consistency check | not semantic correctness |

## Synthetic/real boundary

Recommended primary fixture: synthetic clean journey. It can be minimal, complete, and stable without copying sensitive or noisy real execution evidence. Real fifth-execution artifacts may become a compatibility fixture only after explicit selection, because fifth contains disclosed deviations and therefore is not clean.

Use three fixture families:

- `synthetic-clean`: all valid ordering and freshness evidence present;
- `synthetic-deviation-matrix`: one deviation per fixture, used for fail-closed negative tests;
- `real-compat`: digest-pinned historical executions preserved verbatim, never relabeled clean.

## Verification structure

A future validator should verify exact schemas, strict JSON, digest/byte-count recomputation, ordering timestamps, lane run provenance, freshness completion before scoring, noise-gate outcomes, absence/presence of declared friction classes, and disjoint vocabulary. It should fail closed on missing artifacts, ordering inversion, stale freshness artifacts, unknown friction vocabulary, unexplained absence, or a real-compat fixture being presented as synthetic-clean.

## Recommendation

Implement synthetic fixtures first, with real executions used only as compatibility regressions. Do not rewrite fifth execution into a clean fixture; its deviations are measurement evidence. The clean fixture is a machinery test target, not an adoption claim.

## Non-goals

Do not use a passing clean fixture as evidence of correctness, adequacy, approval, adoption success, reviewer productivity, lane reliability, defect absence, semantic equivalence, or outcome quality.
