# Weekly lane first-observation final capture runbook

Date: 2026-12-05
Status: final capture procedure for the 2026-12-07 window; first observation not executed

## Boundary

This runbook supersedes the operational capture-procedure portions of the rehearsal note while preserving that note as historical evidence. It is structural process preparation only. It does not execute or pre-score the first observation and does not claim lane correctness, reliability, adequacy, operational success, defect detection, approval, resolution, separation, semantic equivalence, or outcome quality.

## Inputs fixed before observation

- observation id: `weekly-execution-chain-2026-12-07`
- repository: `mumei-lang/mumei-demo`
- workflow path: `.github/workflows/execution-chain-lane.yml`
- event: `schedule`
- window: `2026-12-07T05:17:00Z` inclusive through `2026-12-08T05:17:00Z` exclusive
- capture directory: `evidence/weekly-lane-observations/2026-12-07-execution-chain`
- validator output path: `evidence/weekly-lane-observations/2026-12-07-execution-chain-validation.json` (outside the capture directory)

The one-day window accounts for GitHub scheduled-run delay. Do not promote a run outside the window.

## Procedure

### 1. Pre-register before inspecting the result

Write `pre-registration.json` before reading lane output or logs. It must pin the observation id, repository, workflow path, exact window, scoring rubric version, allowed sources, fail-closed conditions, observer actor type, and independence boundary. Result inspection before pre-registration is a procedural deviation and must be disclosed rather than hidden.

### 2. Discover exactly one scheduled run through the workflow-specific endpoint

```bash
gh api 'repos/mumei-lang/mumei-demo/actions/workflows/execution-chain-lane.yml/runs?event=schedule&per_page=10' \
  --jq '.workflow_runs[] | select(.created_at >= "2026-12-07T05:17:00Z" and .created_at < "2026-12-08T05:17:00Z") | [.id,.created_at,.status,.conclusion,.head_sha] | @tsv'
```

Fail closed as `not_established` unless exactly one completed scheduled run exists in the window. A repository-wide run list is not acceptable provenance.

### 3. Capture workflow, jobs, artifact zips, and log bytes before scoring

Run the collector first:

```bash
python3 scripts/capture_weekly_lane_observation.py \
  mumei-lang/mumei-demo <RUN_ID> \
  evidence/weekly-lane-observations/2026-12-07-execution-chain \
  --observation-id weekly-execution-chain-2026-12-07
```

Then capture exact log archive bytes immediately after the run completes and before scoring:

```bash
gh api repos/mumei-lang/mumei-demo/actions/runs/<RUN_ID>/logs > \
  evidence/weekly-lane-observations/2026-12-07-execution-chain/logs.zip
```

Write `logs-capture.json` with exact-key schema `mumei-audit-consumer-pilot.weekly-log-capture/v0`:

```json
{
  "schema": "mumei-audit-consumer-pilot.weekly-log-capture/v0",
  "repository": "mumei-lang/mumei-demo",
  "run_id": 0,
  "api_route": "repos/mumei-lang/mumei-demo/actions/runs/<RUN_ID>/logs",
  "captured_at": "RFC3339 UTC",
  "sha256": "64 lowercase hex",
  "byte_count": 0
}
```

Recompute `sha256` and `byte_count` from stored `logs.zip` bytes. The run id must equal `workflow-run.json.run_id`. If logs are expired, unavailable, or not byte-captured, record a fail-closed capture problem. Screenshots or copied text are not substitutes.

### 4. Inventory artifact zips without executing or extracting them into evidence

Outer artifact zip bytes remain unchanged and digest-pinned. For each zip, produce a structural inventory only:

- enumerate entries in archive byte order without extracting to host paths;
- fail closed on duplicate names, absolute paths, `..` components, drive-letter paths, backslash traversal, symlink entries, or unrepresentable uncompressed sizes;
- record `name`, compressed size, uncompressed size, CRC32 hexadecimal, sha256 of uncompressed bytes, and uncompressed byte count;
- sort only the validation report representation; never reorder or rewrite zip bytes;
- classify the result as `structural_inventory_only`.

No inner file may be executed or semantically interpreted. Extraction for future typed interpretation requires a separately versioned artifact schema, fresh temporary directory, path confinement, and independent recomputation from the pinned outer zip. Absence of a typed rule is `not_interpreted`, not validity.

### 5. Score only after raw capture

Write `scoring.json` only after workflow metadata, jobs, workflow bytes, artifact zips, zip structural inventories, `logs.zip`, and `logs-capture.json` are captured. Missing or malformed evidence is `not_established`. Infrastructure failure and lane-owned failure must not be conflated. Log bytes and zip inventories are process evidence only.

### 6. Regenerate manifest after scoring, then validate externally

```bash
python3 scripts/capture_weekly_lane_observation.py \
  mumei-lang/mumei-demo <RUN_ID> \
  evidence/weekly-lane-observations/2026-12-07-execution-chain \
  --observation-id weekly-execution-chain-2026-12-07 \
  --manifest-only
python3 scripts/validate_weekly_lane_observation.py \
  evidence/weekly-lane-observations/2026-12-07-execution-chain \
  > evidence/weekly-lane-observations/2026-12-07-execution-chain-validation.json
```

The final manifest must include nested artifact files, `logs.zip`, `logs-capture.json`, zip inventory outputs, and scoring artifacts. Validation output remains outside the capture directory to avoid manifest self-reference. Only `verified` may be used as structural validation evidence.

## Fail-closed stop conditions

Stop and record `not_established` if any of the following occurs: zero or multiple candidate runs; non-scheduled event; incomplete run; run-id/API mismatch; unavailable workflow bytes; expired or missing log archive without explicit failure capture; missing artifact zip bytes; unsafe zip structure; digest or byte-count mismatch; scoring before capture; or validator output placed inside the capture directory.

## Machinery gap after this runbook

This runbook incorporates the log-capture and zip-interpretation rules procedurally. Collector/validator automation for those rules is still a later machinery implementation task unless explicitly merged before observation; manual steps must then be byte-pinned and disclosed rather than treated as machinery validation.

## Non-goals

Do not use successful capture, log presence, zip inventory closure, low friction, or absence of findings as evidence of lane correctness, reliability, adequacy, operational success, defect detection, semantic equivalence, approval, or outcome quality.
