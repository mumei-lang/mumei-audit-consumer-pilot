# Go loop-deferred close remeasurement consumer recheck

Date: 2026-12-07. Independent byte/row-presence recheck of mumei-agent#1712 only; no correctness, adequacy, precision, recall, false-alarm-zero, defect-absence, approval, productivity, or outcome-quality claim.

`scripts/validate_go_loop_deferred_close_recheck.py` returns `verified` for `metrics/go-loop-deferred-close-recheck/v0.json`: all 50 internal artifact entries match; packaging 191→191, requests 134→134, click 159→159, urllib3 168→168, dateutil 332→332; added/removed fingerprints 0; verification-status transitions 0; before/after `audit.json` bytes identical in all five repositories. This archive uses the list-shaped `artifacts` manifest format.

Producer patch digest input: `git diff --binary --full-index fd2bc6636c2cb73a4e08933d3704432793280133^1 fd2bc6636c2cb73a4e08933d3704432793280133`; sha256 `5877ad0d6770537275deae3f689dba90f6f95cff5840e85c209e63b1e0088504`, bytes 1241382, blob `66e6cd251c6ca7c0858024ed59f906aff8ffd15a`.

| artifact | sha256 | bytes |
|---|---|---:|
| `metrics/go-loop-deferred-close-recheck/v0.json` | `b1dba5b2697375d1f10706d1cb853f309db8cd03f10e66fc72a4423b42e0d852` | 3063 |
| `scripts/validate_go_loop_deferred_close_recheck.py` | `98a96f47640a16595a7bbaa0270c16d33d209b7fcffe3732ab3af844add36534` | 6625 |
| `evidence/go-loop-deferred-close-recheck/go-loop-deferred-close-remeasurement.tar.gz` | `e6da515eca33a4f29c21b0b84bd65977add85d41c9eba62faee7a14080b4f4ef` | 966168 |
| `evidence/go-loop-deferred-close-recheck/agent-1712.patch` | `5877ad0d6770537275deae3f689dba90f6f95cff5840e85c209e63b1e0088504` | 1241382 |
