# Detector-batch remeasurement consumer recheck

Date: 2026-12-07. Consumer-pilot independently rechecks mumei-agent#1704 from vendored bytes. This is byte and row-presence recomputation only; it is not correctness, adequacy, precision, recall, false-alarm-zero, defect absence, implementation correctness, approval, productivity, or outcome-quality evidence.

## Result

`scripts/validate_detector_batch_recheck.py` returns `verified` for `metrics/detector-batch-recheck/v0.json`.

Independent results:

- archive and internal manifest pins match exactly; all 54 internal artifact-hash entries match their member bytes;
- packaging 190→191 rows and distinct fingerprints 183→184;
- urllib3 167→168 rows and distinct fingerprints 165→166;
- each of those two additions is exactly one new coverage-row fingerprint, with category `coverage`, severity `info`, triage bucket `informational`, evidence tier `unsupported_extraction`, and message text containing `html_text_injection_sink`;
- requests 134→134, click 159→159, dateutil 332→332;
- removed fingerprints 0 and verification-status transitions 0 in all five repositories;
- before/after `audit.json` bytes are identical for requests, click, and dateutil, and differ only where the two coverage rows were added.

## Producer patch digest

`patch_digest_input = git diff --binary --full-index 1268c3bd55834f5d5ac6db8efc0978db707c2a98^1 1268c3bd55834f5d5ac6db8efc0978db707c2a98`

- merge commit: `1268c3bd55834f5d5ac6db8efc0978db707c2a98`
- patch sha256: `ba45d7048421dd7fd11b8c313d3a7abe469e4c530fb55b90b42f95e197a273a0`
- bytes: 904330
- git blob sha: `2d7b83bde81c8b6d71cf907b670976b38a7dbc18`

## Digest pins

| artifact | sha256 | bytes |
|---|---|---:|
| `metrics/detector-batch-recheck/v0.json` | `0f6d16189d520c45e43dc9401c63885235b97c6d99818693fc4c1619ca796b42` | 4393 |
| `scripts/validate_detector_batch_recheck.py` | `f66ff78e5443f6a29c5a2241141cb73df317f375b51301fe8b417eb443a17169` | 6588 |
| `evidence/detector-batch-recheck/detector-batch-remeasurement.tar.gz` | `10026e6b1bb68d6becb08e29a6b9fca7d2df17326f880a7df67462dfd2f52a62` | 704620 |
| `evidence/detector-batch-recheck/agent-1704.patch` | `ba45d7048421dd7fd11b8c313d3a7abe469e4c530fb55b90b42f95e197a273a0` | 904330 |
