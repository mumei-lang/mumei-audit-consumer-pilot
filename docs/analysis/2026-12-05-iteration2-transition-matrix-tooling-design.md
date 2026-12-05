# Iteration-2 transition-matrix tooling design

Date: 2026-12-05
Status: implemented consumer analysis tooling design

## Boundary

The tooling compares producer-recorded rows across rounds 1-4. It never establishes correctness, adequacy, approval, live defect detection, resolution truth, separation, semantic equivalence, copy intent, or outcome quality.

## Implementation

`scripts/build_iteration2_transition_matrix.py` consumes explicit `LABEL=PATH` round roots in declared order and emits:

- canonical JSON `docs/analysis/2026-12-05-iteration2-round1-round4-transition-matrix.json`
- Markdown rendering `docs/analysis/2026-12-05-iteration2-round1-round4-transition-matrix.md`

Inputs are fail-closed: duplicate JSON keys, duplicate cohort/report/benchmark rows, missing benchmark cases, missing candidate artifacts, malformed artifact references, and candidate digest mismatches abort generation.

## State model

Each `(defect_id, run)` row is normalized per round into:

- `measured:<classification verbatim>` when present in a report
- `generation_refused` when present in the refusal artifact
- `planned_not_measured_pre_refusal` / `planned_not_measured_unexplained` when planned but absent from outcomes
- `absent_from_plan` otherwise

The matrix reports adjacent-round transitions and a defect × round state/classification/copy-shape matrix. Classifications remain producer-recorded labels; the tooling does not reinterpret them as resolution truth.

## Observable copy-shape model

The implementation reimplements the pinned decision order without importing producer code:

1. `baseline-copy-byte-identical`: candidate ensures byte-equals benchmark baseline case ensures
2. `baseline-copy-normalized`: equality after whitespace collapsing
3. `exemplar-copy-shaped`: exemplar identifier/arithmetic reuse only when a reference ensures input exists and lacks that shape
4. `other`
5. `other-or-exemplar-unresolved`: no first-class reference ensures input exists, so exemplar vs other cannot be distinguished

Rounds 1-4 do not carry a first-class digest-pinned `reference_ensures` artifact. Therefore rows outside the two baseline-copy tiers are intentionally emitted as `other-or-exemplar-unresolved`, never as proof of either `other` or exemplar copying. This is a syntactic shape classification only and says nothing about intent or semantic copying.

## Validation coverage

Tests cover byte-identical/normalized matching, exemplar positive and negative reference handling, unresolved behavior without reference input, transition construction, refusal re-entry, duplicate-key rejection, candidate digest mismatch, missing benchmark cases, and consistency of the generated real round-1-4 matrix.
