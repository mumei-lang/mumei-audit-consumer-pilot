# Noise-remediation byte consumer recompute

Date: 2026-12-06
Status: v0.7.4 readiness evidence recheck; no detector correctness or false-alarm-zero verdict.

## Independent result

mumei-agent#1683 makes the previously unavailable raw artifacts byte-addressable. The consumer vendored the outer manifest and three tarballs, recomputed every outer archive SHA-256/byte count, extracted the internal manifests in memory, and validated every listed raw file digest without executing producer code.

### Post-noise batch

All five before/after `audit.json` pairs are byte-identical and row counts match exactly: packaging 772/772, requests 381/381, click 734/734, urllib3 415/415, dateutil 337/337. Fingerprint deltas, verification-status transitions and extraction-status differences are zero; all extraction statuses are `full`. The zero-transition claim is independently byte-verified for these five pinned targets under the recorded procedure.

### Type-context correction

The row-presence table independently recomputes exactly: packaging 772→220 with 441 removed/0 added, requests 381→134 with 198/0, click 734→196 with 443/0, urllib3 415→211 with 170/0, dateutil 337→337 with 0/0. Verification-status transitions are zero and extraction statuses remain `full`.

### Adoption noise batch

The controlled aggregate machine table independently recomputes exactly: packaging 7→6, requests 2→2, click 9→9, urllib3 4→5, dateutil 7→7, with exit 0 in all lanes. Six key fingerprint row checks match the producer report, including the packaging EAFP coverage conversion, parse-wheel removal, unchanged dateutil residual row, and urllib3 explicit TYPE_CHECKING coverage row.

## Remaining boundary

agent#1684 provider-fail-closed patch bytes are pinned, but no raw behavioral test output is vendored, so its behavior remains `not_established` here. This recompute establishes byte and row consistency only — never correctness, adequacy, precision, recall, false-alarm-zero, defect absence, implementation correctness, approval, productivity, or outcome quality.
