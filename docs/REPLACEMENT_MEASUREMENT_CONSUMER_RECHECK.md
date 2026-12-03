# Replacement-measurement consumer recheck boundary

`scripts/recheck_replacement_measurement.py` validates the vendored
fixture-backed replacement-iteration measurement evidence
(mumei-agent#1561/#1565) entirely consumer-side. Producer scripts never
execute; artifacts are parsed as data only.

## What is established

- vendored bytes match the pinned producer commit `2fa67daf` exactly —
  fail-closed PINNED_SOURCE integrity (shape, required coverage, stable
  paths, duplicates, digest and size binding)
- config input digests (rows, benchmark fixture, replacement fixture)
  resolve exactly against the vendored bytes
- pure derived rows vs enriched measurement input separation: base semantic
  fields byte-identical across all 213 rows; enrichment adds only
  digest-bound `evidence_refs`
- rows derivation independently recomputed from the vendored loop report —
  false-acceptance/correct-behavior/routing flags and iteration
  justification match the verbatim #1558 semantics and the production
  admission rule
- routing counts independently recounted from row-level data: strict
  discriminatory 0, FA 4/13 final (7 baseline), correct 65/150 final
  (88 baseline) — matching producer aggregation, never trusting it
- the single measurability-loss row is honestly classified and never
  laundered into a clean removal
- v0/v1 candidates artifact refs all resolve digest-exact (78/78),
  canonical shape, unreviewed approval states, v1 inputs pins resolvable
- evidence-grade disclosure present: remediated second execution, never
  silently single-shot; boundary language pins fixture capability only

## What is never established here

- solver reproduction — explicitly `not_established`: the exact producing
  binary cannot be honestly obtained consumer-side, and its absence is
  never silently treated as verification
- approval, correctness, production or business adequacy, semantic
  equivalence
- live LLM replacement capability — the measurement is fixture-backed
  harness exercise only
