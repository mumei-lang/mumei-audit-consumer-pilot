# Schema-registry cross-check gap cause analysis

Date: 2026-12-06
Status: analysis and re-verification runbook only; no producer registry change

## Boundary

This document explains why the consumer-side cross-check in [#263](https://github.com/mumei-lang/mumei-audit-consumer-pilot/pull/263) reports three integration gaps. It does not claim producer-registry completeness or incompleteness as a correctness verdict, does not rank schema quality, and does not authorize editing historical producer artifacts. `integration_state: not_established` remains inventory state, not a failure of producer or consumer correctness.

## Current inventory

At producer commit `77b7e9b05223d72b31e1adeeb253be4c3567ab7c`, the vendored registry contains 34 of the 43 distinct `mumei-demo.*` literals scanned in this consumer repository. Six further literals occur only on mutation/negative-test surfaces and are not integration gaps. Three literals are integration gaps:

| schema literal | consumer use | cause classification |
|---|---|---|
| `mumei-demo.easter3-evidence-pack/v0` | byte re-check of vendored golden-path evidence | probably batch-D long tail, no documented registry exception found |
| `mumei-demo.payment-ledger-evidence-pack/v0` | byte re-check of vendored payment-ledger migration evidence | probably batch-D long tail, no documented registry exception found |
| `mumei-demo.iteration2-replay-sidecar/v0` | compatibility parser for historical replay sidecars | not a simple batch-D omission; it is the known ambiguous legacy versioning case |

## Evidence for the classification

The producer phase-2 plan divides remaining registry-spec work into batches A-D and places “everything else,” including ymd2ord/easter3 golden-path checks and replacement/recheck families, in batch D. The two evidence-pack schemas are still referenced by producer tests and consumer byte re-checks, and no producer document found in this analysis marks them as intentionally outside the registry. Their absence is therefore most plausibly unfinished batch-D inventory digestion.

`iteration2-replay-sidecar/v0` is different. The producer registry design identifies it as the motivating schema-versioning defect: the same v0 string was historically used for incompatible round-3/round-4 layouts. Producer `scripts/package_iteration2_sidecar.py` now emits canonical `iteration2-replay-sidecar/v1`, and v1 is registered. Registering v0 as if it were one ordinary layout would repeat the ambiguity. A producer decision is required: either document v0 as a frozen legacy family with explicit incompatibility notes and consumer shape/epoch separation, or declare it a documented registry exception for pre-registry historical evidence only. Until that decision exists, the consumer gap must remain visible rather than being “fixed” by inference.

## Re-verification runbook after producer batch D

1. Wait for the producer batch-D registry PR(s) to merge. Do not use an unmerged branch or an issue comment as evidence.
2. Record the exact producer merge commit and fetch `schemas/registry.json` bytes at that commit.
3. Replace or add a consumer vendored copy under `evidence/schema-registry/` using a filename containing the full producer commit; do not overwrite the prior vendored registry.
4. Update `profiles/schema-registry-crosscheck/v0.json` with the new producer commit, vendored path, sha256, and byte count in one reviewed consumer PR.
5. Run:
   `python3 scripts/validate_schema_registry_crosscheck.py . profiles/schema-registry-crosscheck/v0.json`
6. Interpret the result exactly:
   - `registered` means only that the literal is present in the pinned registry;
   - a remaining gap is still `not_established` inventory, not hidden and not automatically a producer defect;
   - test-only invented/mutation literals remain test-surface-only by policy.
7. For `easter3-evidence-pack/v0` and `payment-ledger-evidence-pack/v0`, closure requires either a registry entry or an explicit producer-documented exception. Absence of both keeps the gap open.
8. For `iteration2-replay-sidecar/v0`, closure requires the producer's explicit legacy-family decision. A plain batch-D entry that ignores the incompatible historical layouts is not sufficient evidence of resolution.
9. Do not rewrite historical consumer evidence or compatibility validators to make the inventory cleaner. Add a new compatibility profile or registry pin instead.
10. Report the exact producer commit, registry sha256/byte count, consumer validation output, and remaining gap set after re-verification.

## Expected outcomes

- If batch D completes ordinary long-tail registration, the two evidence-pack gaps should disappear from the integration-gap set.
- The replay-sidecar v0 gap may remain even after batch D unless the producer explicitly resolves the legacy ambiguity. That outcome is informative and must not be treated as a validator regression.
