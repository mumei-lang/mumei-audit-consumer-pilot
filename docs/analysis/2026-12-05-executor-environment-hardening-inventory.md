# Executor environment hardening inventory

Date: 2026-12-05
Status: minimal negative-control implementation, sensitivity matrix, and migration-journey hardening inventory

## Boundary

This is environment/process evidence only. It never claims correctness, adequacy, approval, live defect detection, defect absence, resolution, separation, or semantic equivalence.

## Negative-control lane

`validate_executor_negative_control.py` implements the narrow control remaining from the stage-4 evaluation: a pinned-environment replay result and an altered-environment replay result are compared fail-closed. The control is `verified` only when the pinned baseline is complete and the altered environment observably diverges. Exact agreement under the altered environment is a control failure; absent bytes remain missing evidence.

Current status: machinery is implemented and synthetic positive/negative tests pass, but sidecar executor bytes are external and no altered-Z3 execution result is yet persisted in this repository. Therefore real round-4 closure sensitivity remains `not_established`, not failed and not passed.

## Minimal environment sensitivity matrix

| condition | observed round-4 evidence | boundary |
|---|---|---|
| pinned executor plus pinned libz3 runtime | stage replay artifacts exist; exact transcript replay recorded 32/34 rows with PY08-D01/run2 and RS01-D04/run2 mismatches | exact transcript agreement only |
| z3 version pinning | exact replay result records `z3_unpinned: []` | absence of unpinned z3 observations in that run only |
| altered/wrong z3 runtime | no persisted execution bytes | missing evidence; negative-control lane now exists but has not established closure sensitivity |

## Migration golden-path hardening inventory

Priority-ordered friction from T7 first/second executions:

1. **P0 — schema compatibility registry**: real migration execution schema was `mumei.migration-execution/v1` while initial consumer machinery expected another value. Fixed in PR #182; keep explicit versioned schema registry.
2. **P1 — reviewer-time capture**: B5 was absent in both executions; minimal validator now exists, but runbook instrumentation is still required before T7 third execution.
3. **P1 — suppression governance provenance**: historical suppression rationale was unavailable. Future template should require governance record creation at suppression time rather than later reconstruction.
4. **P2 — preexisting adoption state**: both executions were re-execution/review journeys because payment-ledger artifacts already existed. A clean starter-template fixture reset would improve future journey fidelity.
5. **P2 — periodic evidence retrieval**: workflow evidence exists, but artifact download/provenance capture remains manual. Add a small collector script or runbook step.
6. **P3 — candidate identity convention**: migration output uses `split_cents` while review records use `payment_ledger.split_cents`; the builder currently needs an explicit prefix. Prefer producer-visible stable candidate IDs in future machinery.

No implementation beyond the negative-control validator is included here.
