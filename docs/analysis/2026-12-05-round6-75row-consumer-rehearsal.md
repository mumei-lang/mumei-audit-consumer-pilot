# Round-6 75-row consumer rehearsal

Date: 2026-12-05
Status: partial structural rehearsal; gaps explicitly not established

## Boundary

This rehearsal uses deterministic synthetic 15×5 fixtures only. It does not use round-6 outcomes and does not claim round-6 readiness, correctness, adequacy, approval, detection, resolution, separation, measurement outcome truth, copy intent, or semantic equivalence.

## Executed rehearsal

Machine report: `evidence/round6-75row-rehearsal/rehearsal-report.json`.

Verified structurally:

- replay-sidecar closure over 75 unique `(id,run)` ports;
- run1 through run5 coverage for 15 synthetic defect identities;
- semantic-copy input validation over 75 digest-pinned rows;
- absence of central `range(1,4)`-style caps in the audited consumer replay/stage sources;
- fail-closed digest rejection for a mutated run5 port.

## Gaps not established

1. Exact executor replay is not executable because the fixture uses synthetic executor bytes and lacks row-evidence transcripts.
2. Generation/measurement acceptance recheck is not executable because no complete 75-row synthetic iteration-2 bundle exists.
3. Stage1/stage2/stage3/stage5 replay is not executable because full 75-row report/artifact closure is absent.
4. The semantic-copy consumer profile remains diverged from producer #696 v0 semantics.
5. Historical cross-round regression fixtures remain 3-run shaped and cannot prove 75-row outcome preservation.

These are machinery coverage gaps, not measurement outcomes.
