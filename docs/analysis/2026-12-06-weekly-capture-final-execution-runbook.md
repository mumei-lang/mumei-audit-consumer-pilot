# Weekly lane first-observation final execution runbook

Date: 2026-12-06
Status: execution-ready checklist; not the first observation

This runbook removes execution-time judgment. It is operational capture procedure only and is not lane reliability, correctness, approval, or outcome-quality evidence.

## Inputs fixed in advance

| item | value |
|---|---|
| repository | `mumei-lang/mumei-demo` |
| workflow path | `.github/workflows/execution-chain-lane.yml` |
| earliest eligible time | `2026-12-07T05:17:00Z` |
| observation id | `2026-12-07-execution-chain-first` |
| capture root | `evidence/weekly-lane-observations/2026-12-07-execution-chain-first/` |
| capture script | `scripts/capture_weekly_lane_observation.py` |
| validator | `scripts/validate_weekly_lane_observation.py` |

## Step 1 — identify the run id without judgment

Run:

```bash
gh api 'repos/mumei-lang/mumei-demo/actions/workflows/execution-chain-lane.yml/runs?per_page=10' \
  --jq '.workflow_runs[] | [.id,.created_at,.status,.conclusion,.head_sha,.event] | @tsv'
```

Select the first row whose `created_at` is at or after `2026-12-07T05:17:00Z` and whose `status` is `completed`. Do not use an earlier historical run. If no such row exists, stop and record capture as `not_established`; do not substitute another run.

Export the exact integer as `RUN_ID`.

## Step 2 — write pre-registration before capture interpretation

Create `evidence/weekly-lane-observations/2026-12-07-execution-chain-first/pre-registration.json` before reading logs or interpreting outcomes. Use schema `mumei-audit-consumer-pilot.weekly-observation-pre-registration/v1`. It must record the run id in `run_id`, workflow path, capture root in `capture_root`, scheduled window, capture script digest in `capture_script_sha256`, validation script digest in `validation_script_sha256`, and boundary that capture is process evidence only. The validator binds those digests and the capture root only when invoked with the repository root as its first argument and the capture directory as its second argument.

## Step 3 — capture bytes

From the repository root run exactly:

```bash
python3 scripts/capture_weekly_lane_observation.py \
  mumei-lang/mumei-demo "$RUN_ID" \
  evidence/weekly-lane-observations/2026-12-07-execution-chain-first \
  --observation-id 2026-12-07-execution-chain-first
```

Expected capture surfaces: `workflow-run.json`, `jobs.json`, `workflow.yml`, `artifact-inventory.json`, downloadable artifact zip bytes, structural zip inventories, `logs.zip` or explicit log-capture problem, `logs-capture.json`, and `capture-manifest.json`.

## Step 4 — validate structurally before interpretation

Run:

```bash
python3 scripts/validate_weekly_lane_observation.py \
  --pre-scoring . evidence/weekly-lane-observations/2026-12-07-execution-chain-first
```

If outcome is not `verified`, stop interpretation and preserve the validator output. Do not patch artifacts by hand. Capture friction is evidence; it is not to be hidden. This pre-scoring validation intentionally does not require `scoring.json`; final validation after scoring and manifest regeneration does require it and uses the same command without `--pre-scoring`.

## Step 5 — persist results

1. Commit the complete capture root and validator output unchanged. Store validator output outside the capture root at `evidence/weekly-lane-observations/2026-12-07-execution-chain-first-validation.json` to avoid manifest self-reference.
2. Recompute `capture-manifest.json` only if post-capture scoring files are added, using `--manifest-only`.
3. Run the validator again after any manifest regeneration.
4. Report exact capture-root digest inventory, run id, artifact count, log capture state, validation outcome, and problems verbatim.

## Forbidden substitutions

- No historical dry-run as first observation.
- No synthetic fixture.
- No partial run presented as complete.
- No log interpretation before capture validation.
- No conversion of capture success into lane correctness, reliability, productivity, or outcome-quality evidence.
