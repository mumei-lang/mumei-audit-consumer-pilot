# Measurement-series index rounds-1–5 backfill

Date: 2026-12-06
Status: consumer-owned structural backfill; no semantic re-interpretation

## Result

Rounds 1–5 can be machine-backfilled from vendored bundle bytes. The index now records exact plan digests, row/defect counts, cohort composition, strengthening-principles line digests, pinned executor identity, benchmark input digests, and case counts for every round. All five consecutive links through round-5→round-6 are machine-verified as structural chains.

## Recomputed values

| round | rows | defect ids | cohort composition T/C/H/A | guidance sha256 |
|---|---:|---:|---|---|
| round-1 | 26 | 10 | 3/8/6/9 | `904d2a8cbb75ecf6494c0f3dc4d45038ca17970b835d2325cfd5acb0d75324e1` |
| round-2 | 29 | 11 | 6/8/6/9 | `719866f5bfccad34e9fced619277cbf658573adc63bbf18e57e8b3a11d922d8a` |
| round-3 | 32 | 12 | 9/8/6/9 | `719866f5bfccad34e9fced619277cbf658573adc63bbf18e57e8b3a11d922d8a` |
| round-4 | 41 | 15 | 18/8/6/9 | `93834a1072cb29b59357a9bf1aa301d7c6b4703bbe4c2afcf233753397dd2745` |
| round-5 | 41 | 15 | 18/8/6/9 | `d25208ce63039da0efb0799ca72436b6d012b8a4c51d675826cb4238720fbbd8` |

## Chain classification

- round-1→2, round-2→3, round-3→4: `expansion_machine_verified` because predecessor row sets are exactly preserved and rows are added;
- round-4→5: `same_defect_population_same_rows` because row sets are exactly identical while guidance changes;
- round-5→6: `same_defect_population_extended_runs` because defect ids are the same, round-5 rows are preserved, and round-6 completes/extends runs.

This is evidence-chain structure only. It does not imply cross-era quantitative comparability, semantic equivalence, correctness, measurement truth, copy intent, approval, or outcome quality.
