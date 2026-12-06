# Round-7 vendored-evidence regression coverage completion

Date: 2026-12-06
Status: coverage assessment and narrow completion only

## Boundary

This document describes structural regression coverage for vendored round-7 evidence. It does not claim measurement correctness, executor safety, live defect detection, adequacy, approval, lane reliability, semantic equivalence, or outcome quality.

## Coverage after [#260](https://github.com/mumei-lang/mumei-audit-consumer-pilot/pull/260)

The round-7 regression entries already re-executed stage1 and stage3 for both lanes and checked persisted verified artifacts. That satisfied the original stage1/stage3 regression requirement, but coverage was not complete in one narrow respect: stage5 had a persisted `verified` result while the Markdown report bytes needed to re-run it were not vendored in this repository. The consumer-owned source pin pointed at producer `docs/analysis/2026-12-06-iteration2-round7-measurement-report.md`, so stage5 could not independently regress against missing input bytes.

## Completion in this change

The shared round-7 measurement report bytes are now vendored once at `evidence/iteration2-real-bundles/round7/round7-measurement-report.md`. The regression checker verifies that the vendored bytes match both lane-local report-source pins exactly, then re-executes stage5 for each lane with lane-specific section selection and row/refusal count expectations.

Expected structural values:

| lane | stage1 rows | stage3 rows | stage5 rows | stage5 refused rows |
|---|---:|---:|---:|---:|
| protection | 29 | 29 | 29 | 58 |
| naturalistic | 60 | 60 | 60 | 27 |

## Remaining non-coverage, explicitly not hidden

Stage0, stage2, and exact-executor replay remain persisted-artifact checks in this regression fixture rather than fresh re-execution. The replay sidecar bytes and executor bytes needed for those layers are not vendored in this repository. This is a deliberate size/supply-boundary limitation, not evidence that those stages are currently invalid. The fixture therefore does not claim complete stage0/stage2/exact replay closure.

## Regression interpretation

A future failure in re-executed stage1, stage3, or stage5 is a consumer-validator or vendored-byte regression signal and must be investigated before any round-7 compatibility change is merged. A persisted-only artifact still cannot establish fresh re-execution; it is historical structural evidence only.
