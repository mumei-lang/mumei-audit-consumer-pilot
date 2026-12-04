# native-object-acceptance lane red-main analysis — 2026-12-04

## Triage verdict

Not a #111 regression and not external state drift in the vendored evidence:
the lane was red from its introduction in #110 (CI failure at 9dd4653d, the
introducing commit, identical failure at 1927993f). The defect is in the test
expectations, not the lane semantics.

## Root cause

`test_stale_build_id_binding_fails` asserts `overall == "failed"` when the
descriptor `build_id` is replaced with a well-formed but wrong digest. Detecting
that staleness requires recomputing the snapshot binding — which is exactly
what the replay through the pinned mumei binary does. Without the pinned
toolchain, the honest outcome is `not_established`: the consumer cannot
independently recompute the producer-internal snapshot serialization, and
`evidence_fingerprint` is a producer configuration fingerprint, not a
consumer-recomputable digest of public fields. The test was the only
replay-dependent test missing the solver-presence skipif guard, so it was red
in every environment without the exact pinned binary — including CI, which
never has one (by design: the workflow documents live replay as local-only).

Additionally the guard `_solver_present()` tested file existence only. Any
digest-drifted local binary (routine after rebuilding mumei) made
replay-dependent tests run and fail with `not_established`, so the suite was
red locally too even though the lane was behaving honestly.

## Why the old expectation was wrong

`failed` means the evidence is internally inconsistent or digest-broken —
established negative knowledge. `not_established` means the check could not
run. A well-formed but stale `build_id` is indistinguishable from a fresh one
without re-executing the snapshot logic; claiming `failed` without the pinned
toolchain would be fabrication of negative evidence, the mirror image of
fabricating success. Fail-closed vocabulary must not be invoked for checks
that never executed.

## Fix (minimal, no evidence semantic change)

- skipif guard added to `test_stale_build_id_binding_fails`, matching the
  other replay-dependent tests
- `_solver_present()` is now digest-aware: it verifies the binary at the path
  matches the pinned `mumei_binary_sha256`, so replay tests run only when the
  pinned toolchain is genuinely present and skip honestly on drift

No lane semantics changed: the recheck script itself is untouched. Offline
digest/negative-space validation coverage in CI is unchanged; live replay
coverage remains local-only with the genuinely pinned binary, as documented in
the workflow. Producer independence boundaries are untouched.

## Verification

- full suite: 915 passed, 8 skipped (skips are the replay-dependent tests under
  a drifted local binary — honest degradation, locally re-runnable with the
  exact pinned toolchain)
- in CI (no binary): offline tests pass, replay tests skip — the same green
  outcome the workflow design intends
