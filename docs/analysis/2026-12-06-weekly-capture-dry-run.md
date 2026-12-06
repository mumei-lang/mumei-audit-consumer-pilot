# Weekly lane capture dry-run

Date: 2026-12-06
Status: historical-run machinery dry-run completed; this is not the 2026-12-07 first weekly observation

## Boundary

This dry-run exercises capture machinery against historical scheduled run `46467304928` only. It does not interpret lane outcome and does not claim lane correctness, reliability, adequacy, operational success, defect detection, approval, measurement quality, or outcome quality.

## Inputs

- repository: `mumei-lang/mumei-demo`
- workflow: `.github/workflows/execution-chain-lane.yml`
- historical run id: `46467304928`
- observation id: `weekly-dry-run-2026-11-30-not-first-observation`
- capture root: `evidence/weekly-lane-dry-run/2026-11-30-execution-chain`

## Procedure executed

1. wrote pre-registration before scoring;
2. captured workflow-run metadata, jobs, workflow bytes, artifact inventory, non-expired artifact zip bytes, artifact zip structural inventory, `logs.zip`, and `logs-capture.json`;
3. wrote dry-run scoring as `not_applicable` because no lane outcome interpretation was performed;
4. regenerated `capture-manifest.json` after scoring;
5. validated externally into `evidence/weekly-lane-dry-run/2026-11-30-validation.json`.

## Result

Structural validation outcome: `verified`; manifested files: 10; problems: 0.

Captured log evidence: `logs.zip` sha256 `0e433e191ee3382e2a22d24354394a269a13ba9c473166e32aabe50c3335dddd`, 17,219 bytes. Artifact zip sha256 `987f396a82ff3fbc44fb2436bad7103c24b2d187c730cbd2527405cf1e758db9`, 1,301 bytes. Zip internal entries were inventoried structurally only and not executed or semantically interpreted.

## Machinery changes validated

The capture machinery now writes log bytes/capture metadata and artifact zip structural inventories required by the final first-observation runbook. The validator fail-closed checks their schemas, digest/byte-count recomputation, run-id binding, exact manifest coverage, and structural zip inventory validity.

## Limitations

- This was a dry-run over a historical run, not tomorrow's first observation.
- `not_applicable` scoring means machinery rehearsal only; it is not a lane pass/fail result.
- The successful historical capture does not guarantee future artifact/log availability.
