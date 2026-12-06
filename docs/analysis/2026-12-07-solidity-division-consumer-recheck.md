# Solidity division remeasurement consumer recheck

Date: 2026-12-07. Independent byte/row-presence recheck of mumei-agent#1709 only; no correctness, adequacy, precision, recall, false-alarm-zero, defect-absence, approval, productivity, or outcome-quality claim.

`scripts/validate_solidity_division_recheck.py` returns `verified` for `metrics/solidity-division-recheck/v0.json`: all 50 internal artifact entries match; packaging 191→191, requests 134→134, click 159→159, urllib3 168→168, dateutil 332→332; added/removed fingerprints 0; verification-status transitions 0; before/after `audit.json` bytes identical in all five repositories. This archive uses the list-shaped `artifacts` manifest format.

Producer patch digest input: `git diff --binary --full-index 63e7f5490078a413053ab92e822d422a0a42c2d1^1 63e7f5490078a413053ab92e822d422a0a42c2d1`; sha256 `b15721bcf6748a5fca6db8875db5093a0a3c448dfdc2dcba66e99e532b3641d4`, bytes 888802, blob `9c22efaad110180c464f1199f3730060572cec99`.

| artifact | sha256 | bytes |
|---|---|---:|
| `metrics/solidity-division-recheck/v0.json` | `e017018a70cd4ac63babdf639623287f242e9d847a0f706f113e6165876af860` | 3722 |
| `scripts/validate_solidity_division_recheck.py` | `4197aba070672d6f602cb81c8c8a90d370e7ee5f47b9dbee1ad6b1a001972405` | 6595 |
| `evidence/solidity-division-recheck/solidity-division-remeasurement.tar.gz` | `b80740eba9b42225b6dbf5c3092bf5d0019b6ba8f370991832eec516e42ffa33` | 693949 |
| `evidence/solidity-division-recheck/agent-1709.patch` | `b15721bcf6748a5fca6db8875db5093a0a3c448dfdc2dcba66e99e532b3641d4` | 888802 |
