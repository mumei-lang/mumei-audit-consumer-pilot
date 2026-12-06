# Resource lifecycle remeasurement consumer recheck

Date: 2026-12-07. Independent byte/row-presence recheck of mumei-agent#1710 only; no correctness, adequacy, precision, recall, false-alarm-zero, defect-absence, approval, productivity, or outcome-quality claim.

`scripts/validate_resource_lifecycle_recheck.py` returns `verified` for `metrics/resource-lifecycle-recheck/v0.json`: all 50 internal artifact entries match; packaging 191→191, requests 134→134, click 159→159, urllib3 168→168, dateutil 332→332; added/removed fingerprints 0; verification-status transitions 0; before/after `audit.json` bytes identical in all five repositories. This archive uses the list-shaped `artifacts` manifest format.

Producer patch digest input: `git diff --binary --full-index 9d4ea3f7268e86a804d10aa69262c9cff1c0d830^1 9d4ea3f7268e86a804d10aa69262c9cff1c0d830`; sha256 `da09da65674b97fa57577ed3572b750f3fadf565affedf844120a2254e4b1dce`, bytes 887580, blob `5ed65eb94487d870401861a5ee132f3916dde2aa`.

| artifact | sha256 | bytes |
|---|---|---:|
| `metrics/resource-lifecycle-recheck/v0.json` | `0d683663b6e45408756244e9802ebf72e8d9c897bce078a37ab901f81ef5ba96` | 3058 |
| `scripts/validate_resource_lifecycle_recheck.py` | `63fdc270116555d75d43f0f3051a2aa11646ebb65ca4e8845e15bd84921a9e44` | 6601 |
| `evidence/resource-lifecycle-recheck/resource-lifecycle-remeasurement.tar.gz` | `a423d804dc9f6071c899c94b68a834602dab85a7d27e51a3574183fedfbc96a0` | 693881 |
| `evidence/resource-lifecycle-recheck/agent-1710.patch` | `da09da65674b97fa57577ed3572b750f3fadf565affedf844120a2254e4b1dce` | 887580 |
