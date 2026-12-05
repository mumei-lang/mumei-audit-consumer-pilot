# Executor environment hardening inventory

Date: 2026-12-05
Status: negative-control implementation completed with live altered-z3 and unset-loader evidence, deepened sensitivity matrix, and migration-journey hardening inventory

## Boundary

This is environment/process evidence only. It never claims correctness, adequacy, approval, live defect detection, defect absence, resolution, separation, or semantic equivalence.

## Negative-control lane

`validate_executor_negative_control.py` implements the narrow control remaining from the stage-4 evaluation: a pinned-environment replay result and an altered-environment replay result are compared fail-closed. The control is `verified` only when the pinned baseline is complete and the altered environment observably diverges. Exact agreement under the altered environment is a control failure; absent bytes remain missing evidence.

Current status: machinery is implemented and live round-4 evidence is persisted under `evidence/iteration2-real-bundles/round4/consumer_verification/environment-negative-control/`. The pinned environment used z3 `4.14.1.0` and produced parseable outputs for 34/34 rows. The altered environment used system z3 `4.8.12.0` bytes whose raw sha256 is `110399eb5b056236772889505fce7a9e862a81653f941e20da2d213d2a02d8a5`; gzip-compressed bytes are stored beside the results. The live pinned-vs-altered comparison diverged in 29/34 rows and 37/68 variant transcript comparisons. `negative-control-validation.stdout.json` is `verified` with zero problems, and the stricter summary validator `environment-control-validation.stdout.json` confirms 29 parseable divergent rows, zero altered-environment errors, and distinct pinned/altered z3 versions. This establishes environment sensitivity only; it does not resolve the separate exact-transcript replay mismatches and never claims correctness or defect detection.

## Minimal environment sensitivity matrix

| condition | observed round-4 evidence | boundary |
|---|---|---|
| pinned executor plus pinned libz3 runtime | stage replay artifacts exist; exact transcript replay recorded 32/34 rows with PY08-D01/run2 and RS01-D04/run2 mismatches | exact transcript agreement only |
| z3 version pinning | exact replay result records `z3_unpinned: []` | absence of unpinned z3 observations in that run only |
| altered/wrong z3 runtime | system z3 4.8.12.0 live execution diverged in 29/34 rows and 37/68 variant transcript comparisons | environment sensitivity established; not a correctness or defect-detection claim |
| `LD_LIBRARY_PATH` unset soname fallback | system `libz3.so.4` resolved silently; same 29/34 divergent rows as explicit altered-z3, and 68/68 variant transcripts exactly matched the explicit altered-z3 control | quantifies wrong-but-plausible soname-trap exposure only; never establishes which output is correct |
| glibc/runtime dependency floor | executor dynamically depends on libc plus libffi/libm/z/libzstd/tinfo/libstdc++/libz3/libgcc_s; max observed glibc version symbol is `GLIBC_2.34`, host glibc is 2.35 | dependency inventory only; no altered-glibc execution is claimed |

## Unset-loader soname trap quantification

The additional control under `evidence/iteration2-real-bundles/round4/consumer_verification/environment-soname-trap-control/` intentionally omitted `LD_LIBRARY_PATH` while keeping the exact executor and all input digests pinned. The loader silently resolved `/lib/x86_64-linux-gnu/libz3.so.4` with sha256 `110399eb5b056236772889505fce7a9e862a81653f941e20da2d213d2a02d8a5`. The pinned environment again completed 34/34 rows; the unset-loader environment exactly matched pinned outputs for only 5/34 rows and diverged for 29/34 rows. The divergent row set was exactly the same set as the explicit altered-z3 control, and all 68/68 variant transcripts were equal between unset-loader and explicit altered-z3 execution. `negative-control-validation.stdout.json` is `verified` with zero problems, and the stricter summary validator `environment-control-validation.stdout.json` confirms 29 parseable divergent rows, zero altered-environment errors, and distinct pinned/altered z3 versions.

Divergent rows: GO03-D06/run1, GO03-D06/run2, GO03-D06/run3, PY01-D10/run1, PY01-D10/run2, PY03-D03/run1, PY03-D03/run2, PY06-D01/run1, PY06-D01/run2, PY06-D01/run3, PY07-D01/run1, PY07-D01/run2, PY07-D01/run3, PY08-D01/run1, PY08-D01/run3, RS01-D04/run1, RS03-D02/run3, SOL01-D07/run2, SOL01-D07/run3, TS01-D07/run3, TS03-D04/run1, TS03-D04/run2, TS03-D04/run3, TS03-D09/run1, TS03-D09/run2, TS03-D09/run3, TS04-D01/run1, TS04-D01/run2, TS04-D01/run3.

This is quantitative evidence that the soname fallback changes executor outputs on digest-pinned inputs. It is not evidence that either output is correct, and it does not resolve the separate exact-transcript replay mismatches.

## Migration golden-path hardening inventory

Priority-ordered friction from T7 first/second executions:

1. **P0 — schema compatibility registry**: real migration execution schema was `mumei.migration-execution/v1` while initial consumer machinery expected another value. Fixed in PR #182; keep explicit versioned schema registry.
2. **P1 — reviewer-time capture**: B5 was absent in both executions; minimal validator now exists, but runbook instrumentation is still required before T7 third execution.
3. **P1 — suppression governance provenance**: historical suppression rationale was unavailable. Future template should require governance record creation at suppression time rather than later reconstruction.
4. **P2 — preexisting adoption state**: both executions were re-execution/review journeys because payment-ledger artifacts already existed. A clean starter-template fixture reset would improve future journey fidelity.
5. **P2 — periodic evidence retrieval**: workflow evidence exists, but artifact download/provenance capture remains manual. Add a small collector script or runbook step.
6. **P3 — candidate identity convention**: migration output uses `split_cents` while review records use `payment_ledger.split_cents`; the builder currently needs an explicit prefix. Prefer producer-visible stable candidate IDs in future machinery.

This inventory does not implement the migration-journey hardening items; the implementation added here is limited to the executor environment-control runner and its persisted evidence.
