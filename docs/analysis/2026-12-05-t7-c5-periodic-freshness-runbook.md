# T7 C5 periodic freshness runbook and machinery

Date: 2026-12-05

## Boundary

This is process-evidence machinery only. It does not claim correctness, adequacy, approval, defect absence, detection, resolution, separation, productivity, or semantic equivalence.

## Gap

T7 fourth correctly scored C5 `not-established`: the periodic run artifact predated execution, so re-reading and digest-pinning it did not satisfy the pre-registered freshness rule. Freshness must mean the verification run starts at or after the execution start timestamp and completes successfully before scoring.

## Required future execution procedure

1. Record `execution_started_at` before any consumer-journey evidence is read.
2. Trigger the periodic lane immediately after the gate-reading step.
3. Preferred trigger: `gh workflow run mumei-post-adoption-periodic.yml --ref main`.
4. If dispatch returns HTTP 403/permission failure, do not bypass permissions or fabricate freshness. Use the transparent push fallback: update `.mumei/periodic-freshness-trigger.json` with a fresh nonce through the normal reviewed PR path. The workflow path trigger now includes that file.
5. Wait for the triggered run to complete. Capture run metadata and artifact bytes.
6. Run `scripts/validate_periodic_freshness.py` with the execution start timestamp. It fails closed when the run predates execution, is unsuccessful, artifact bytes are absent, or any entry is not exit 0/status success.
7. Only a `verified` freshness validation may make the noise-gate `artifact_freshness` input true for C5. The noise-gate result still does not itself establish C5.

## Machinery implemented

- `scripts/validate_periodic_freshness.py`: fail-closed freshness validation and digest-pinned capture-record generation.
- `scripts/trigger_periodic_freshness.py`: workflow-dispatch helper. On HTTP 403 it reports the nonce fallback and can write the nonce file locally when explicitly requested; it never pushes or bypasses review.
- `.mumei/periodic-freshness-trigger.json` plus workflow path trigger: transparent reviewed fallback path.

## Residual limitation

The fallback creates repository noise and requires normal review latency. That is preferable to misrepresenting stale evidence as fresh. If the organization grants workflow-dispatch permission, the preferred path avoids the fallback.
