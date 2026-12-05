# Payment decision chain consumer re-check

This lane independently re-checks producer-published payment_ledger decision application evidence for P1, L2, P6, P7 and L6 using vendored bytes copied from `mumei-lang/mumei-demo` without executing producer code.

The consumer recomputes strict JSON shape, retrieval-recorded event body digests, actor-policy binding, application input identities, packet retirement/retention, current readiness/pack/traceability digest consistency, and the reverse byte chain. Starting from current lane `requirements.json`, it reverses exactly the row changes enumerated by L6 and P7, treats P6 as a zero-change defer, reverses L2, and requires byte-exact arrival at the P1 after-state. P7/L6/P1/L2 consumed packet files are absent from the current producer tree; P6/L3/L5 remain open.

`verified` means only internal byte/schema/declaration consistency. Retrieval-recorded events are producer-declared acquisition records: their external occurrence, truth, authority and timestamps are not established. The lane never claims approval, correctness, production or business adequacy, resolution, host semantic equivalence, or semantic equivalence of any implementation.

A producer pin update is intentionally outside this lane. If mumei-demo decision evidence changes, the vendored bytes and pin must be refreshed in a separately scoped consumer PR.
