# Spec-exit metrics backfill

Round-exit metrics were backfilled only where vendored evidence supports fail-closed recomputation.

## Established by this backfill

- Refusal rates for rounds 1–6 recompute from plan cohort keys plus `candidate_generation.refused_rows` bytes. Round 7 was already lane-established.
- Resolution rates for rounds 1–6 recompute as `false_acceptance_resolution / all measured report rows` from vendored report bytes. Round 7 was already lane-established.
- Round-6 copy distribution reuses the round-6 byte-expression backfill: one byte-expression-copy row among 31 measured rows.

## Honest limitation

Rounds 1–5 copy-tier distributions remain `not_established` because the vendored evidence does not pin copy-tier labels for those rounds. Resolution/refusal values are syntactic within-round process counts only; they are not cross-era semantic equivalence, measurement truth, specification quality, or outcome-quality evidence. The readiness element therefore remains `partial`.
