# Lane C runner-log consumer re-check

Date: 2026-12-06
Role: independent consumer consistency re-check of mumei-demo [#751](https://github.com/mumei-lang/mumei-demo/pull/751)

## Boundary

This re-check validates byte pins, manifest completeness, retry-table/log consistency, completion counts, and the disclosed first-success-only selection structure. It does not execute producer scripts and does not establish defect-detection quality, implementation correctness, adequacy, approval, semantic equivalence, operational success, or outcome quality.

## Inputs

Producer commit: `d500c470f5d0e04732b1cbc00726808a7c916a53` (`mumei-demo` main after #751/#760).

Raw artifact pins at authoring time:

| artifact | sha256 | bytes |
| --- | --- | ---: |
| `metrics/lane-c-runner-log-recheck/v0.json` | `1140bbb6105923a0759f7335ddcef72037c0fe01fc8775d8b4a1526efc024c10` | 11372 |
| `evidence/lane-c-runner-log-recheck/PINNED_SOURCE.json` | `66f824ea173bb0f8888865f65b4abbf58265d0a233f3ca4c6e011cafe03886e4` | 5404 |

## Results

Machine-checkable artifact: `metrics/lane-c-runner-log-recheck/v0.json`.

- Vendored byte pin validation: 28/28 files matched sha256 and byte count.
- Runner manifest validation: all 26 non-manifest runner files matched sha256 and byte count.
- Retry table: 21 specimens; completion split independently matches 16 measured / 5 `not_measured`.
- `not_measured` set: `go-01-inventory-api`, `go-03-auth-gateway`, `rs-01-bank-core`, `sol-03-staking-rewards`, `ts-03-invoice-cli`.
- Exact retry-count matches against the authoritative status log: 15 rows.
- Minimum (`+`) rows: 5 rows. Their early invocations predate the log, so their full counts are not byte-verifiable from the vendored log alone.
- `py-01-expense-tracker`: table count 12, status-log invocation count 11. The producer documents two invocation-artifact failures; this row is therefore a documented but not fully byte-verifiable difference, not an unqualified exact verification.
- Selection structure within the vendored log: all 16 measured rows have exactly one recorded success event and zero recorded invocations after first success; all 5 `not_measured` rows have no recorded success event.

## Consumer finding

The producer claim that retry counts are independently verifiable is only **partially established**. The vendored evidence materially improves transparency, but exact verification applies to 15 rows. Five `not_measured` rows are explicit minimums because the first batch predates the status log, and the `py-01` count includes invocation-artifact accounting not fully represented as independent bytes. This does not contradict the disclosed conservative-minimum framing, but it should not be overstated as complete independent verification. Likewise, measurement-wide first-success-only behavior is only partially established: the vendored log contains no post-success invocation, while the earliest pre-log invocations are outside the byte-verifiable surface.

## Unreached cases

- The earliest pre-status-log batch invocations are absent as bytes.
- Broken-driver invocation-artifact failures are not independently reconstructable from the authoritative log alone.
- Per-file or per-extraction failure rates remain unobservable because failed runs write no partial coverage.
- No claim is made about audit correctness, detection quality, false alarms, or the correctness of the underlying extractor.
