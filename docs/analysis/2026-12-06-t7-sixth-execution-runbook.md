# T7 sixth execution runbook

Date: 2026-12-06
Status: prepared; execution remains gated on weekly first-observation capture and structural validation

## Boundary

Operational checklist only. It does not execute T7 sixth, score any criterion, or claim correctness, adequacy, approval, adoption success, productivity, semantic equivalence, lane reliability, or outcome quality.

## Gate before execution

1. Confirm `docs/analysis/2026-12-06-t7-sixth-execution-preregistration.md` is unchanged since finalization unless a superseding pre-registration was merged before evidence reading.
2. Confirm the weekly first observation exists under `evidence/weekly-lane-observations/` and `python3 scripts/validate_weekly_lane_observation.py . <capture-dir>` returns `verified`.
3. If capture machinery failed, stop. Fix or version friction according to the pre-registration; do not silently override the timing gate.
4. Record `execution_started_at` before reading consumer-journey evidence.

## Difference from fifth execution

- Sixth is a longitudinal process replicate, not a closure correction or additional success evidence.
- Existing adoption state is not reset; record it as friction.
- C2 remains structurally `not-measurable` unless a separately registered independent human participant joined before execution.
- C5 freshness must come from a completed successful periodic run created at or after `execution_started_at`; stale or pending runs are insufficient.

## Execution checklist

1. Verify pinned machinery digests against the pre-registration table; any drift creates a new measurement generation and forbids silent pooling with fifth.
2. Record execution start, actor-role provenance, automation assistance, and gate-reading record.
3. Create fresh candidate-list and disposition artifacts; verify count consistency.
4. Execute the payment-ledger starter-template adoption/review journey without reading round-5/6/7 outcome artifacts.
5. Capture adoption manifest and post-adoption verification outputs.
6. Trigger periodic freshness, preferring workflow dispatch. If forbidden, use only the transparent nonce fallback through the normal reviewed PR path.
7. Wait for completion; capture exact run id, metadata, artifact bytes, digest index, and freshness validation output.
8. Record suppression governance evidence or explicit absence.
9. Record reviewer-time events/closeout and structured friction.
10. Create per-artifact sha256/byte-count manifest before scoring.
11. Construct criterion-specific noise-gate inputs and run `scripts/validate_adoption_noise_gate.py`; treat `established` only as permission to score.
12. Score C1-C7 fail-closed under the pre-registered rules.

## Longitudinal matrix append

After scoring, append one row to `fixtures/t7-clean-journey-longitudinal/v0.json` only if the fixture schema has an explicit sixth row or is first extended in a reviewed PR. The row must reference real artifact paths/digests, execution-start/end timestamps, criterion outcomes, and friction counts. If any required evidence is missing, record `not_established`; never synthesize a clean journey.

## Stop conditions

Stop as `not_established` if the weekly gate is unmet, machinery digests drift without a new pre-registration, freshness evidence is stale/pending, artifact digests mismatch, or required occurrence-time evidence is absent.
