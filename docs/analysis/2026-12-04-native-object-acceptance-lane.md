# Machine-TV native-object acceptance consumer lane (#108)

## What is independent, what is not

- **Independent recomputation**: digest/content identity of every vendored
  byte (descriptor, source, bundle record, pinned binary) is recomputed
  consumer-side with no producer code. This is byte identity only — never
  semantic meaning.
- **Same-toolchain finite observation**: verdict consistency replay runs
  through the pinned mumei binary (`native-bundle recheck-object-acceptance`).
  It is finite, bounded-profile observation — machine-readable classified
  as `same_toolchain_finite_observation`, never independent semantic
  recomputation.
- **Producer-declared, unresolved**: the producer's verdict independence
  would require a second implementation. None exists. The report keeps
  this visibly `producer_declared_unresolved`.

## Honest degradation

- vendored inputs absent → `missing_evidence`, never success
- pinned binary absent or digest-mismatched → `not_established` with digest
  identity still honestly reported; a different binary would be a
  different-toolchain observation, so the lane refuses to upgrade it
- malformed/tampered/flipped/truncated evidence → `failed`, fail closed
  without traceback

## Never supported here

Host ABI semantics, unbounded correspondence, semantic equality,
correctness, adoption, approval, semantic equivalence — pinned in the
machine-readable `never_supported` list. `checks_not_performed` negative
space must be present and non-empty in both the vendored descriptor and
the replay output; truncation fails closed.

## CI posture

The lane's offline validation (digests, shapes, negative space, tamper
fail-closed paths) runs in CI. Live replay tests skip honestly where the
pinned binary is absent — vendored producer bytes are never re-executed
as a substitute for the harness.
