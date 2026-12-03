# easter3 evidence pack consumer re-check

`scripts/recheck_easter3_pack.py` re-checks the vendored `dateutil.easter.easter` method-3
evidence pack consumer-side, without executing any producer script or fixture text.

What is established: content identity of vendored bytes, requirement-matrix structure,
finite host observations cross-checked by two consumer-owned implementations, the
exhaustive in-domain truncated/floored concordance sweep reproduced consumer-side,
the verified range envelope re-derived from consumer arithmetic, and the mutation
matrix structure including the M7 accepted fidelity gap.

What is never established: host semantic equivalence, business/calendrical adequacy,
methods 1/2 behavior, `datetime.date` construction, the `ValueError` path, non-integer
input behavior, and any out-of-domain host behavior. The exhaustive concordance sweep
is bounded-domain evidence over `[1583, 4099]` only — the host domain is all integers.

Verification reruns require an explicitly supplied trusted `MUMEI_BIN`; without one the
check is `not_established`, never silently skipped. Malformed, missing or tampered
evidence fails closed.
