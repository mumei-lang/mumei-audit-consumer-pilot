# Clean-journey longitudinal matrix

This note records the initial longitudinal matrix for T7 consumer-journey evidence.

## Result

`fixtures/t7-clean-journey-longitudinal/v0.json` contains five append-only execution rows, T7 first through fifth. Only T7 fifth is linked to the canonical real-compat clean-journey fixture. Rows first through fourth are longitudinal execution evidence and are explicitly not clean journeys. Key records are digest-pinned from the vendored evidence roots, and missing expected records are honestly enumerated per execution.

## Extension contract

The matrix reserves `t7-sixth` as the next append-only execution. Synthetic rows are prohibited, and before execution the sixth state remains `not_established`. The validator rejects hidden series completion and rejects canonical-fixture linkage on pre-canonical rows.

Boundary: longitudinal fixture-series structure only; no adoption success, correctness, productivity, semantic equivalence, lane reliability, or outcome-quality claim.
