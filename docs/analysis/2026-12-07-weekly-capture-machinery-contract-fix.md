# Weekly capture machinery contract fix

Date: 2026-12-07. This is a pre-observation machinery correction only. It is not the first weekly observation, lane scoring, or correctness/reliability/adequacy/outcome-quality evidence.

## Gap corrected before the observation window

The final execution runbook required invocation as `python3 scripts/validate_weekly_lane_observation.py . <capture-dir>` and required the pre-registration to bind the run id, capture root, and capture/validation script digests. The validator previously accepted only one positional argument and its v0 exact-key schema could not represent those required bindings. That made the documented first-observation contract impossible to execute as written.

The correction is additive and backward compatible:

- one-argument validation of historical v0 captures remains accepted;
- two-argument validation treats the first argument as the repository root and the second as the capture directory;
- schema `mumei-audit-consumer-pilot.weekly-observation-pre-registration/v1` adds exactly `run_id`, `capture_root`, `capture_script_sha256`, and `validation_script_sha256`;
- v1 fails closed if repository-root binding is absent, the capture root does not resolve to the capture directory, either script digest mismatches, or the workflow run id differs;
- explicit `--pre-scoring` validation can check raw capture bytes before `scoring.json` exists, while final validation still requires scoring bytes after manifest regeneration;
- no scoring semantics, lane classification vocabulary, artifact semantics, or T7 pinned machinery changed.

The final execution runbook now names the v1 fields explicitly and specifies that validation output is stored outside the capture root to avoid manifest self-reference.

## Verification

- `tests/test_weekly_lane_observation.py`: 38 passed, including v1 valid/missing-binding/run-id/capture-root/digest/exact-key mutation cases;
- `scripts/check_ci_lane_coverage.py --root .`: `verified`, no problems;
- `scripts/preflight_weekly_capture.py .`: `verified`, no problems;
- historical dry-run validation through the two-argument contract remains `verified` because v0 compatibility is retained; this dry-run is explicitly not the first observation.

## Digest pins

| artifact | sha256 | bytes |
|---|---|---:|
| `evidence/weekly-capture-machinery-fix/preflight-output.json` | `42d5e45fba75e9b142f467341c86186586ebfc4e0d871ec7064c7f0ca4ba4a8d` | 336 |
| `evidence/weekly-capture-machinery-fix/lane-coverage-output.json` | `f8dc2c4126d7dc15d51aea43469a989d229645632fc3a165267a5503e023f8fb` | 7203 |
| `evidence/weekly-capture-machinery-fix/dry-run-two-arg-validation-output.json` | `9d51d7a88c80dd1c9712673b931d5216626c5b5169e27ba6d13375ce94488c5b` | 316 |
| `scripts/validate_weekly_lane_observation.py` | `7d96d466054e41dd1501926da056c784eb4c02f392f19713a6bf8b4862c1fe1b` | 14279 |
| `docs/analysis/2026-12-06-weekly-capture-final-execution-runbook.md` | `f95003fd7434a3a9e578901e64729cee0035cbd50e40cdcc8b0d39ea0f1a8fd6` | 4083 |
| `profiles/weekly-capture-preflight/v0.json` | `e75add4c30727aa19f481f62ecb65f2a72d8124d45594d59c9927622f5f9cfdb` | 934 |

## Addendum 2026-12-12: validator containment migration re-pin

`scripts/validate_weekly_lane_observation.py` was migrated in the R3b-capture
containment batch (whole-tree gate before first byte read, lexical capture-root
binding, per-read pin closure). This is a containment hardening change only:
no measurement raw evidence, capture, verdict, or boundary was modified. The
derived preflight profile `profiles/weekly-capture-preflight/v0.json` was
narrowly re-pinned (the validator script pin digest/byte_count only) — no
historical evidence bytes were rewritten. The historical digest-pin table
above remains byte-immutable.

Current post-migration pins:

| artifact | sha256 | bytes |
| --- | --- | ---: |
| `scripts/validate_weekly_lane_observation.py` | `4f71a15a57928769cabd23e6f2de5bd91aac28b4e8a9753089688864d8a4bcd0` | 15373 |
| `profiles/weekly-capture-preflight/v0.json` | `bfe6f85ef2ce81562c8e67ae3be8d19a406cbc952e31cb0bc648b90f4201aa9e` | 934 |
