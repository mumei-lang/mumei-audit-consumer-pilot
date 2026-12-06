# Precondition/tx.origin remeasurement consumer recheck

Date: 2026-12-07. Consumer-pilot independently rechecks mumei-agent#1699 from vendored bytes. This is byte and row-presence recomputation only; it is not correctness, adequacy, precision, recall, false-alarm-zero, defect absence, implementation correctness, approval, productivity, or outcome-quality evidence.

## Result

`scripts/validate_precondition_txorigin_recheck.py` returns `verified` for `metrics/precondition-txorigin-recheck/v0.json`.

Independent results:

- archive and internal manifest pins match exactly; all 50 internal artifact-hash entries match their member bytes;
- packaging 190→190, requests 134→134, click 159→159, urllib3 167→167, dateutil 332→332;
- for all five repositories: removed fingerprints 0, added fingerprints 0, verification-status transitions 0, extraction status `full`, spec-extraction-gap delta 0;
- before/after `audit.json` bytes are identical for all five repositories.

## Producer patch digest

`patch_digest_input = git diff --binary --full-index 855bac4ce798403fd3e3d614a5b4ed43d656fde8 444498d8bc43012dff75529777c7685b5204e5ed`

- merge commit: `444498d8bc43012dff75529777c7685b5204e5ed`
- patch sha256: `9646759ffd70327b398f982dcd530758873a6c62e4ba2e3fb2e67b2384cb4e61`
- bytes: 906226
- git blob sha: `024c940d03773d2c141a3ba5e4b0909648870b64`

## Digest pins

| artifact | sha256 | bytes |
|---|---|---:|
| `metrics/precondition-txorigin-recheck/v0.json` | `97cc36bfc7917e222e6765b1e17dcf5104e49744aff3b5613f804cc901992d4e` | 2941 |
| `scripts/validate_precondition_txorigin_recheck.py` | `555c4a52538821930c62f33ebf03d641e1fb1b01e279ac152270f9bc5e569a56` | 5441 |
| `evidence/precondition-txorigin-recheck/precondition-txorigin-remeasurement.tar.gz` | `7d296675b3e57e6701c4c919a5907c9c77a2c3cd8080323cc3212fa6f29395c4` | 703165 |
| `evidence/precondition-txorigin-recheck/agent-1699.patch` | `9646759ffd70327b398f982dcd530758873a6c62e4ba2e3fb2e67b2384cb4e61` | 906226 |
