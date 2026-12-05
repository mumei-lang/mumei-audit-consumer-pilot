# Weekly lane first-observation capture rehearsal

Date: 2026-12-05
Status: capture rehearsal completed; first weekly observation not executed

## Boundary

This document rehearses capture machinery and run-id provenance wiring only. It does not claim that the weekly lane is correct, reliable, adequate, productive, or successful. It does not score the rehearsal run as a lane result and does not inspect round-5 or round-6 outcomes.

## Machinery corrections made during rehearsal

1. `capture_weekly_lane_observation.py` now rejects an API response whose `id` differs from the requested run id.
2. `workflow-run.json` now records `repository`, `workflow_id`, `run_number`, and `run_attempt` in addition to the workflow path/event/status timestamps.
3. Workflow bytes are mandatory: capture fails closed if the workflow path or head SHA is unavailable.
4. Non-expired artifact zip bytes are downloaded, digest-pinned, and never extracted.
5. `capture-manifest.json` covers nested artifact files as well as top-level JSON/YAML files.
6. `--manifest-only` supports the required two-pass procedure: raw capture first, scoring second, then manifest regeneration so the final scoring bytes are digest-pinned.
7. `validate_weekly_lane_observation.py` now checks repository/workflow-path provenance, `event == "schedule"`, completed status, the pre-registered schedule window, required capture files, exact keys, digest closure, and root-confined paths.

## Rehearsal evidence

Rehearsal target: historical scheduled run `46467304928` of `mumei-lang/mumei-demo` workflow `.github/workflows/execution-chain-lane.yml`.

The artifact is stored at `evidence/weekly-lane-capture-rehearsal/2026-11-30-run-46467304928/` and is explicitly labeled `rehearsal-run-46467304928-not-first-observation`. Its validation result is `verified` with zero problems and is stored outside the capture directory at `evidence/weekly-lane-capture-rehearsal/2026-11-30-validation-result.json` to avoid manifest self-reference. The run metadata records:

- repository: `mumei-lang/mumei-demo`
- workflow path: `.github/workflows/execution-chain-lane.yml`
- event: `schedule`
- status: `completed`
- created at: `2026-11-30T16:54:48Z`
- run number: 1
- workflow id: `434989159`

The artifact inventory contains one non-expired artifact zip, digest-pinned at byte count 1,301. The zip was not extracted.

This rehearsal also confirms why the first-observation window must tolerate GitHub schedule delay: the cron is `17 5 * * 1`, while the rehearsal run was created at 16:54 UTC on the same scheduled date. Exact run provenance therefore comes from the workflow-specific endpoint plus event/date-window validation, not from assuming a precise start minute.

## Runbook for the 2026-12-07 first observation

All times UTC. Do not read or interpret the run result before writing the pre-registration file.

### 1. Pre-register before inspecting results

Create `evidence/weekly-lane-observations/2026-12-07-execution-chain/pre-registration.json` with:

- `observation_id`: `weekly-execution-chain-2026-12-07`
- `target_repository`: `mumei-lang/mumei-demo`
- `workflow_path`: `.github/workflows/execution-chain-lane.yml`
- `scheduled_window_start`: `2026-12-07T05:17:00Z`
- `scheduled_window_end`: `2026-12-08T05:17:00Z`
- the same scoring rubric version, allowed sources, fail-closed conditions, observer actor type, and independence boundary used in the rehearsal shape

The window is one day because GitHub scheduled runs can be delayed. A run outside this window cannot be promoted into this observation.

### 2. Discover the run only through the workflow-specific endpoint

After the run completes, list candidate runs with the workflow-specific endpoint:

```bash
gh api 'repos/mumei-lang/mumei-demo/actions/workflows/execution-chain-lane.yml/runs?event=schedule&per_page=10' \
  --jq '.workflow_runs[] | select(.created_at >= "2026-12-07T05:17:00Z" and .created_at < "2026-12-08T05:17:00Z") | [.id,.created_at,.status,.conclusion,.head_sha] | @tsv'
```

Fail closed as `not_established` if there is not exactly one completed scheduled run in the window. Do not use a repository-wide runs list as provenance.

### 3. Capture raw evidence before scoring

```bash
python3 scripts/capture_weekly_lane_observation.py \
  mumei-lang/mumei-demo <RUN_ID> \
  evidence/weekly-lane-observations/2026-12-07-execution-chain \
  --observation-id weekly-execution-chain-2026-12-07
```

The collector fails closed on run-id mismatch and missing workflow-pinning metadata. It writes workflow metadata, jobs, workflow bytes at the run head SHA, artifact inventory, and downloadable artifact zips.

### 4. Score only after raw capture

Write `scoring.json` using the pre-registered rubric. Missing or malformed capture evidence is `not_established`; infrastructure failure and lane-owned failure must not be conflated.

### 5. Regenerate the manifest and validate

Because scoring is written after the first capture pass, regenerate the manifest before validation:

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

Only a `verified` validation result may be used as structural evidence for the first observation. Write the validation result outside the observation directory; a validator output inside the directory cannot simultaneously describe and be digest-pinned by the final manifest without self-reference.

## Remaining gaps

- Artifact zips are digest-pinned but intentionally not extracted; if scoring requires lane-internal artifact contents, a separate byte-level extraction rule must be pre-registered.
- Log bytes are not yet captured; jobs metadata alone may be insufficient to distinguish some infrastructure failures from lane-owned failures.
- This rehearsal used a historical run selected solely to test wiring. It is not the first weekly observation and must not be counted as one.
