# Generic-class-base remeasurement consumer recheck

Date: 2026-12-07. Consumer-pilot independently rechecks mumei-agent#1695/#1696 from vendored bytes. This is byte and row-presence recomputation only; it is not correctness, adequacy, precision, recall, false-alarm-zero, defect absence, implementation correctness, approval, productivity, or outcome-quality evidence.

## Result

`scripts/validate_generic_class_base_recheck.py` returns `verified` for `metrics/generic-class-base-recheck/v0.json`.

Independent results:

- archive and internal manifest pins match exactly; all 50 internal artifact-hash entries match their member bytes;
- packaging 190→190, requests 134→134, urllib3 167→167, dateutil 332→332;
- click 176→159 rows, distinct fingerprints 173→158, exactly 15 fully removed coverage fingerprints, 0 added fingerprints, and 0 verification-status transitions;
- the row/fingerprint difference is explicit: 15 rows come from the 15 fingerprints fully removed, while 2 further rows come from two fingerprints that remain present but each decrease from 2 rows to 1 row. Thus total row reduction is `15 + 2 = 17`, not a contradiction of the 15 removed-fingerprint count;
- extraction status is `full` in both sides for all five repositories.

## Producer patch digests

- implementation #1695 merge `4c25e28605180f6244f3f0c840e7ae30fb5f1175`: patch sha256 `520f561f03757c6729aa6766be568e29a2245949c45059e29b2a1051a3d229de`, bytes 17876, git blob `e911c6c6693dbfe9e661f0414af23971512bd9fe`.
- evidence #1696 merge `a0fc7cae4cad752a64e35c25f1201a5b3577b915`: patch sha256 `7578fc021d06cc623aa56c8522bb06232557b2bc2cfe99322eec3602c80dc306`, bytes 909514, git blob `7f737a03125c4ea280cd8cfa78a32a66757ba452`.

## Digest pins

| artifact | sha256 | bytes |
|---|---|---:|
| `metrics/generic-class-base-recheck/v0.json` | `fc542731626dfc1b13419418ae236f07493cf3f90cf5584c1c14ca436a2d710a` | 4837 |
| `scripts/validate_generic_class_base_recheck.py` | `c42681ec95a4ce2a4a0424c83c4d4f897e4eb9f1df29dd45001176ae9e461dfb` | 6585 |
| `evidence/generic-class-base-recheck/generic-class-base-remeasurement.tar.gz` | `d66f2446a2843e4b37cab2618e5cf5881a3a3cc766d98f13ac3359962ba38eae` | 705539 |
| `evidence/generic-class-base-recheck/agent-1695.patch` | `520f561f03757c6729aa6766be568e29a2245949c45059e29b2a1051a3d229de` | 17876 |
| `evidence/generic-class-base-recheck/agent-1696.patch` | `7578fc021d06cc623aa56c8522bb06232557b2bc2cfe99322eec3602c80dc306` | 909514 |
