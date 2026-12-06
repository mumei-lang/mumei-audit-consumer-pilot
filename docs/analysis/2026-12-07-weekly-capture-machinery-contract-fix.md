# Weekly capture machinery contract fix

Date: 2026-12-07. This is a pre-observation machinery correction only. It is not the first weekly observation, lane scoring, or correctness/reliability/adequacy/outcome-quality evidence.

## Gap corrected before the observation window

The final execution runbook required invocation as `python3 scripts/validate_weekly_lane_observation.py . <capture-dir>` and required the pre-registration to bind the run id, capture root, and capture/validation script digests. The validator previously accepted only one positional argument and its v0 exact-key schema could not represent those required bindings. That made the documented first-observation contract impossible to execute as written.

The correction is additive and backward compatible:

- one-argument validation of historical v0 captures remains accepted;
- two-argument validation treats the first argument as the repository root and the second as the capture directory;
- schema `mumei-audit-consumer-pilot.weekly-observation-pre-registration/v1` adds exactly `run_id`, `capture_root`, `capture_script_sha256`, and `validation_script_sha256`;
- v1 fails closed if repository-root binding is absent, the capture root does not resolve to the capture directory, either script digest mismatches, or the workflow run id differs;
- no scoring semantics, lane classification vocabulary, artifact semantics, or T7 pinned machinery changed.

The final execution runbook now names the v1 fields explicitly and specifies that validation output is stored outside the capture root to avoid manifest self-reference.

## Verification

- `tests/test_weekly_lane_observation.py`: 33 passed, including v1 valid/missing-binding/run-id/capture-root/digest/exact-key mutation cases;
- `scripts/check_ci_lane_coverage.py --root .`: `verified`, no problems;
- `scripts/preflight_weekly_capture.py .`: `verified`, no problems;
- historical dry-run validation through the two-argument contract remains `verified` because v0 compatibility is retained; this dry-run is explicitly not the first observation.

## Digest pins

| artifact | sha256 | bytes |
|---|---|---:|
| `evidence/weekly-capture-machinery-fix/preflight-output.json` | `42d5e45fba75e9b142f467341c86186586ebfc4e0d871ec7064c7f0ca4ba4a8d` | 336 |
| `evidence/weekly-capture-machinery-fix/lane-coverage-output.json` | `f8dc2c4126d7dc15d51aea43469a989d229645632fc3a165267a5503e023f8fb` | 7203 |
| `evidence/weekly-capture-machinery-fix/dry-run-two-arg-validation-output.json` | `56ad055d45e667913a0429145675978c5c4a87aea62559f0c30a24705f2a5dd3` | 294 |
| `scripts/validate_weekly_lane_observation.py` | `30fa4f09d20c3a45cc7126d6dd4f3a085d0fa94b2d79d71af6588aa1aba38fd7` | 13590 |
| `docs/analysis/2026-12-06-weekly-capture-final-execution-runbook.md` | `67ca6332e327e63eedc4cd307199d24601b0af95f7c579a5bb79c55da4f80fdb` | 3870 |
| `profiles/weekly-capture-preflight/v0.json` | `1b7d9f393229541e547b9a019d125a9d4d0d1da3d9fb4fe0448a8825cfe09785` | 934 |
