# PL-B/PL-C consumer preparation checklist

Date: 2026-12-05
Status: consumer-side watch checklist for newly measured round-4 rows

## Boundary

This checklist organizes future consumer inspection. It does not claim implementation correctness, adequacy, approval, live defect detection, resolution, separation, or semantic equivalence. `false_acceptance_resolution` below is the producer measurement classification reproduced from digest-pinned round-4 report rows, not an independent consumer judgment that a defect was resolved.

## Rows and round-4 evidence shape

Both rows are new in round-4 and appear in the training cohort with three runs each:

| row | round-4 run classifications | common evidence shape |
|---|---|---|
| PY07-D01 (PL-B replay acceptance) | run1-3 `false_acceptance_resolution` | vacuity `artifact_schema=mumei-demo.replay-witness-evaluation/v1`, verdict `nonempty_witness_replayed`; retention `artifact_schema=mumei-demo.baseline-witness-retention-evaluation/v0`, verdict `retained`; row evidence, retention evidence, and vacuity evidence digest references; post-replacement buggy/fixed outcomes `refuted`/`proven`; no operational failure |
| PY08-D01 (PL-C rounding composition) | run1 `false_acceptance_resolution`; run2 `not_resolved` with buggy/fixed `inconclusive`/`inconclusive`; run3 `not_resolved` with buggy/fixed `proven`/`proven` | same artifact schema and digest-reference shape as PY07-D01; no operational failure |

## Consumer watch checklist for future rounds

For each PY07/PY08 row and run, check these mechanically before drawing any conclusion:

1. **Presence and coverage**: row remains in the frozen plan, candidate bytes exist, and adopted/refused accounting remains exact and disjoint.
2. **Artifact references**: row evidence, retention evidence, and vacuity evidence references resolve to digest-pinned bytes in the bundle.
3. **Schema stability**: record `artifact_schema` exactly. Do not compare raw schema-v0 and schema-v1 fields without normalization.
4. **Vacuity control**: record verdict and boundary verbatim. `nonempty_witness_replayed` is only scaffolding evidence; never promote it to resolution or correctness.
5. **Baseline witness retention**: record verdict, provenance classification, evaluator identity, and digest. A `retained` verdict is retention evidence only.
6. **Post-replacement outcomes**: compare buggy/fixed outcome pair exactly (`refuted`/`proven`, `inconclusive`/`inconclusive`, `proven`/`proven`, or other), because the pair is more informative than the final classification label alone.
7. **Operational failure separation**: check `operational_failure` before interpreting measurement classification. Infrastructure failure must remain distinct from model or measurement outcome.
8. **Replay closure**: check whether sidecar bytes for the row exist and whether stage-2 vacuity/witness closure is `verified` or `not_established`.
9. **Cross-run drift**: compare runs within the row before comparing rounds. PY08-D01 already shows intra-row divergence in round-4; treating the row as a single uniform result would erase evidence.
10. **Cross-round comparability**: compare only same row/run lineage with schema/cohort/refusal metadata attached; never use these rows alone for aggregate improvement claims.

## Immediate consumer preparation gaps

- The round-4 consumer evidence already includes stage-0/1/2/3 replay outputs, but PL-B/PL-C should receive row-specific scrutiny in future retroactive or forward replay because their training-cohort behavior is non-uniform.
- Any future witness schema migration must include a normalization note before trend comparison.
- No consumer claim is currently established about why PY08-D01 run2/3 differ; that causal question is outside the deterministic replay boundary.
