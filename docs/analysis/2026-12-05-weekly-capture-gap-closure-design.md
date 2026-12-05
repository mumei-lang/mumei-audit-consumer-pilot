# Weekly lane capture gap closure design

Date: 2026-12-05
Status: design for the first weekly scheduled observation; no observation executed here

## Boundary

This document closes capture-design gaps for the weekly lane observation machinery. It is structural process design only. It does not claim lane correctness, reliability, adequacy, defect detection, operational success, approval, resolution, separation, semantic equivalence, or outcome quality.

## Gap 1 — workflow log bytes are not captured

Current capture pins workflow-run metadata, workflow file bytes, job metadata, and artifact zip bytes, but not workflow log bytes. Re-reading a web page later is not byte-pinned evidence.

### Design

For each accepted scheduled run, capture the exact GitHub Actions log archive bytes immediately after the run completes and before scoring:

```bash
gh api repos/mumei-lang/mumei-demo/actions/runs/<run_id>/logs > logs.zip
```

Store as `logs.zip` in the observation directory. Also store `logs-capture.json` with exact-key schema `mumei-audit-consumer-pilot.weekly-log-capture/v0`:

```json
{
  "schema": "mumei-audit-consumer-pilot.weekly-log-capture/v0",
  "repository": "mumei-lang/mumei-demo",
  "run_id": 0,
  "api_route": "repos/mumei-lang/mumei-demo/actions/runs/<run_id>/logs",
  "captured_at": "RFC3339 UTC",
  "sha256": "64 lowercase hex",
  "byte_count": 0
}
```

Rules:

- recompute sha256 and byte count from the stored bytes, never trust API metadata;
- the run id in `logs-capture.json` must exactly equal `workflow-run.json.run_id`;
- if the API returns no archive, logs are expired, or bytes cannot be captured, record a fail-closed capture problem; do not substitute screenshots or manually copied text;
- log content is process evidence only and is not interpreted as lane correctness or operational success;
- digest-pin `logs.zip` and `logs-capture.json` in `capture-manifest.json` after scoring artifacts are complete.

## Gap 2 — artifact zip internal interpretation rule is undefined

Current capture pins artifact zip bytes but does not define whether or how inner entries are interpreted. That is sufficient for byte preservation but insufficient for reproducible structural validation.

### Design: two-layer rule

Layer 1, always required — zip byte preservation:

- keep the artifact zip bytes unchanged;
- pin outer zip sha256 and byte count in `artifact-inventory.json` and `capture-manifest.json`;
- never treat outer digest equality as evidence that inner content is correct.

Layer 2, structural inventory only — no execution and no semantic interpretation:

- enumerate zip entries in byte order without extracting them to host paths;
- reject archives with duplicate entry names, absolute paths, `..` path components, drive-letter paths, backslash path traversal, symlink entries, or entries whose uncompressed size cannot be represented exactly;
- record for each entry: `name`, compressed size, uncompressed size, CRC32 as hexadecimal, sha256 of uncompressed bytes, and uncompressed byte count;
- sort only the validation report representation; never reorder or rewrite the zip bytes;
- classify this inventory as `structural_inventory_only`; it must not be represented as correctness, adequacy, lane success, defect detection, or semantic-equivalence evidence.

Layer 3, optional future typed interpretation:

- extraction or schema interpretation is allowed only for an explicitly versioned artifact schema;
- extraction must occur in a fresh temporary directory with path confinement, never in the observation directory;
- validators must independently recompute inner bytes from the pinned outer zip rather than trusting producer-generated inner digest fields;
- absence of a typed interpretation rule is fail-closed as `not_interpreted`, never silently treated as valid content.

## First-observation procedure update

For the 2026-12-07 05:17 UTC window:

1. fail closed unless exactly one completed scheduled run exists in the pre-registered window;
2. capture exact run metadata and verify run id consistency before artifact capture;
3. capture workflow bytes, jobs, artifact zips, and `logs.zip` before scoring;
4. generate zip structural inventories without executing inner content;
5. score structural validation only after capture;
6. regenerate `capture-manifest.json` after scoring artifacts are written;
7. write validation output outside the observation directory so the manifest does not depend on its own result.

## Implementation checklist for a later machinery PR

- extend `capture_weekly_lane_observation.py` with log-archive capture and exact-key `logs-capture.json` emission;
- extend the artifact inventory with per-entry structural records using safe in-memory zip inspection;
- extend `validate_weekly_lane_observation.py` to require log capture for non-expired logs and to recompute outer/inner digests;
- add regression tests for duplicate zip entries, traversal paths, symlink entries, expired/missing logs, run-id mismatch, outer digest mismatch, and inner digest mismatch.

Execution of the first weekly observation remains schedule-dependent and is not performed in this design PR.
