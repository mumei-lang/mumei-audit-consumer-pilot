# Data-driven generalization of the decision-application re-check — 2026-12-04

## What changed

`scripts/recheck_decision_application.py` no longer hard-codes lane identity.
Lane name, requirement row, traceability mirror id, expected before/after
transition, open-row surfaces, artifact filenames, and the six producer schema
versions now come from a `lane_descriptor` object embedded in the bundle's
`PINNED_SOURCE.json` (schema
`mumei-audit-consumer-pilot.decision-application-lane-descriptor/v0`). The
easter3 R2 bundle carries its descriptor explicitly; a future lane (first
candidate: payment_ledger P1) is pinned by writing data, not by editing the
harness.

## Minimal input a future lane needs

A vendored bundle with: (1) `PINNED_SOURCE.json` containing per-file sha256
pins, producer paths/revisions, and a valid `lane_descriptor` (lane,
requirement_id, traceability_requirement_id, expected_transition,
before/after_open_rows, artifact_names for the 11 artifact roles, schemas for
the 6 producer artifact families); (2) the artifact bytes themselves —
event record, application, consumed packet, actor policy, requirements
before/after + lane copy, traceability, evidence pack, readiness report,
contract source. No harness code change is required; the same engine validates
the lane purely from descriptor data (proven by
`test_synthetic_second_lane_verifies_without_code_changes`, which rewrites the
easter3 surface into a synthetic payment-shaped lane and verifies clean).

## Fail-closed descriptor validation

Absent/malformed descriptor, unsupported descriptor schema version, missing
required keys, or descriptor/artifact mismatch (wrong lane, wrong row, wrong
transition, wrong pack schema) all fail closed — `not_established` for a
descriptor that cannot be parsed into a valid pinning surface, `failed` for
evidence that contradicts a valid descriptor.

## easter3 regression invariance

Outcome, check names/count/order (31), pass/fail per check, digests, lane/row
report fields, and every boundary string (`boundary`, `packet_binding_source`,
`chain_binding_basis`, `fixture_cap_distinction`) are byte-identical to the
pre-generalization report, pinned by
`test_easter3_report_surface_unchanged_by_generalization`. Exactly two
diagnostic detail strings changed: they now print the full lane id
`real_migration_easter3` where they previously printed the shorthand
`easter3` — strictly more precise, no semantic difference; the shorthand was
not derivable from descriptor data and keeping it would have hardened a
lane-specific display name into the engine.

## What is still not verified

- no real payment_ledger P1 decision exists — this slice touches no real lane,
  performs no decision application and no external event retrieval
- retrieval-recorded evidence remains producer-declared acquisition evidence
  only; live retrieval mode remains unimplemented (explicitly out of scope)
- the decision remains a business/domain record — correctness, adequacy,
  business approval, GitHub authenticity, and semantic equivalence are never
  established in either direction
- the descriptor schema is v0; producer artifact schema families are pinned
  per-lane and any producer schema migration must be pinned explicitly, never
  silently absorbed
