# Type-constructor remeasurement consumer recheck

Date: 2026-12-06
Status: v0.7.4 readiness evidence recheck; no detector correctness verdict.

## Independent result

mumei-agent#1685 publishes byte-addressable raw evidence for the post-#1682 type-constructor controlled remeasurement. The consumer independently validated the outer archive pin and all 50 internal manifest entries in memory.

The row-presence table recomputes exactly: packaging 220→190 with 21 removed/0 added, requests 134→134 with 0/0, click 196→176 with 14/0, urllib3 211→167 with 32/0, and dateutil 337→337 with 0/0. Verification-status transitions are zero, extraction statuses remain `full`, and spec-gap counts are unchanged in every target.

## Boundary

This establishes byte integrity and row/fingerprint transition consistency only. It does not prove remaining rows are true defects, removed rows were false alarms in every semantic context, implementation correctness, adequacy, precision, recall, false-alarm-zero, approval, productivity, or outcome quality.
