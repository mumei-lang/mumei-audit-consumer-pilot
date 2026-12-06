# Post-#1711 specimen measurement consumer recheck

Date: 2026-12-07. Independent byte/scoreboard-consistency recheck of mumei-agent#1713 only; no correctness, adequacy, precision, recall, false-alarm-zero, defect-absence, approval, productivity, or outcome-quality claim.

`scripts/validate_specimen1713_recheck.py` returns `verified` for `metrics/specimen-1713-recheck/v0.json`: all 115 internal artifact entries match; exactly 16 original specimens are present; defect-status counts recomputed from each `audit/coverage.json` total 50/171 detected; `go-02-logscan-cli` is 4/10 with 0 fixed false alarms; `sol-01-token-vault` has 1 fixed false alarm; every specimen has audit exit 0 and consistent fixed-finding count accounting; `run.log` agrees with the recomputed table. Raw fixed-audit findings can exist without being counted as false alarms when the scoreboard's fixed finding list excludes them; this recheck verifies the scoreboard accounting, not detector correctness.

Producer patch digest input: `git diff --binary --full-index 18add61350bc60ef8fd92b075efd32437dfb7f3a^1 18add61350bc60ef8fd92b075efd32437dfb7f3a`; sha256 `d0a9bd0ff8f8e5b14425656ec44217bf490349701760318f61407152fc9e2290`, bytes 365233, blob `03952ce98ee17645f304aa9d427fbe8bdade65ba`.

| artifact | sha256 | bytes |
|---|---|---:|
| `metrics/specimen-1713-recheck/v0.json` | `6965547d424dd8f1121859f7df36e1d28ff0e9f77521118cc96c8eacf22946f6` | 4553 |
| `scripts/validate_specimen1713_recheck.py` | `27d964c64ec217f909a2153bc74dfd8381e960a3a025597a0ae7d1018be53dd6` | 6714 |
| `evidence/specimen-1713-recheck/post-1711-specimen-measurement.tar.gz` | `58f643e49339c42fe490df6bcdbf360295cbe94713074adfdd008c5024dd8dae` | 283765 |
| `evidence/specimen-1713-recheck/agent-1713.patch` | `d0a9bd0ff8f8e5b14425656ec44217bf490349701760318f61407152fc9e2290` | 365233 |
