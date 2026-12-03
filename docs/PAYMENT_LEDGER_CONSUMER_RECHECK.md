# Payment-ledger consumer re-check

The payment-ledger pack under `evidence/payment-ledger-pack/` is vendored byte-for-byte from `mumei-lang/mumei-demo` at the immutable revision recorded in `PINNED_SOURCE.json`. The consumer re-check is offline and never executes producer scripts.

## What the consumer independently establishes

- **Content identity:** every digest-pinned artifact is recomputed byte-for-byte.
- **Finite arithmetic observations:** pinned split/fee/payout observations agree with consumer-owned integer arithmetic. These are finite observations only.
- **Structural matrix integrity:** requirement ids, mutation-control shape, target anchors, traceability linkage structure, and approval vocabulary validate consistently.
- **Business-decision visibility:** remainder ownership, rounding policy, overdraft legality, and fee treatment remain `needs_review`/`unreviewed`. Artifact creation is not approval.
- **Template provenance:** the pre-existing `split_cents` template remains provenance-only and non-adoption evidence.

## What is never established

The harness never establishes host semantic equivalence, business-domain adequacy, overdraft legality, rounding-policy adequacy, remainder ownership, or production payment behavior. Dynamic string-keyed accounts, ledger history, exceptions, and real payment-system behavior remain outside the bounded evidence domain.

## Division-domain boundary

Python `//` floors while mumei integer division truncates. The pinned contract restricts division-bearing atoms to non-negative operands, where the two semantics coincide. Negative amounts and host flow-reversal behavior are deliberately outside the formal domain rather than silently reinterpreted.

## Failure semantics

Digest tampering, hidden provenance, business-decision laundering, actorless approval, mutation-result tampering, removed boundary text, malformed JSON, and non-object artifacts fail closed. Missing additive evidence is `not_established` only where the pack format permits absence; digest-pinned corruption is failure.
