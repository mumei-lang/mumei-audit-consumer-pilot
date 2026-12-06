# Error-swallow remeasurement consumer recheck

Date: 2026-12-07. Independent byte/row-presence recheck of mumei-agent#1707 only; no correctness, adequacy, precision, recall, false-alarm-zero, defect-absence, approval, productivity, or outcome-quality claim.

`scripts/validate_error_swallow_recheck.py` returns `verified` for `metrics/error-swallow-recheck/v0.json`: all 54 internal artifact-hash entries match; packaging 191→191, requests 134→134, click 159→159, urllib3 168→168, dateutil 332→332; added/removed fingerprints 0; verification-status transitions 0; before/after `audit.json` bytes identical in all five repositories.

Producer patch digest input: `git diff --binary --full-index 5b05b508064568aec867eadae1911d183d67e0f1^1 5b05b508064568aec867eadae1911d183d67e0f1`; sha256 `22e2136378a9235727ae34716d0e49bac0a10e1d4903a1ee26cb8d3aca64cf6d`, bytes 906358, blob `277944b1e12ce0cb49ba7ed9ca3ca2c357887be2`.

| artifact | sha256 | bytes |
|---|---|---:|
| `metrics/error-swallow-recheck/v0.json` | `19dc86ab5b47a5535324eafb7be35c036d78837ecdd9cd7c80e57d811d32b99e` | 3718 |
| `scripts/validate_error_swallow_recheck.py` | `72359fa948dc497f422a1afdea6fe8004bb872fe57cae9085b362b3d88db7dc2` | 6365 |
| `evidence/error-swallow-recheck/error-swallow-remeasurement.tar.gz` | `e923c47857c43e799bf709d07ee30a73291d773b38c49d1a46452073890dba06` | 705382 |
| `evidence/error-swallow-recheck/agent-1707.patch` | `22e2136378a9235727ae34716d0e49bac0a10e1d4903a1ee26cb8d3aca64cf6d` | 906358 |
