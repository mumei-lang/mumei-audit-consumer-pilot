# Migration trust report — consumer re-check (consumer-pilot#99)

## What is independently recomputed

The consumer re-derives the deterministic `mumei-demo.migration-trust-report/v0`
per-lane reports wholesale from the vendored migration evidence bytes —
never importing or executing producer code, with the taxonomy pinned
consumer-side in `scripts/recheck_migration_trust_report.py`:

- digest edge outcomes (report input pins, chain pins, pack artifact digests) recomputed byte-exactly;
- artifact id/path bindings against the consumer-pinned canonical path rules;
- the pack presence floor and open-row packet coverage derived from vendored requirements bytes;
- semantic layer classification shape (digest edges are `content_identity` of bytes only; semantic edges carry `present`, never `established`, and never `content_identity`);
- `by_class` counters, the links-not-established vocabulary and fail-closed dispositions;
- **object equality** between the re-derived per-lane reports and the vendored producer report. A report that is not an honest function of the bytes it pins diverges and fails closed, even when every outer digest layer is machine-repaired.

## What remains producer-declared

Every semantic edge content: readiness verdicts, approval surfaces, decision
packets, validation verdicts, provenance records, refinement review records,
spec-quality producer output. The re-derivation verifies their shape and
internal consistency — never their truth. Traceability correspondences stay
`assumed_correspondence`. Mutation controls and host observations stay
`finite_observation` — bounded, never correctness.

## What remains not established

The pinned links-not-established vocabulary: host semantic equivalence,
approval or human review, implementation correctness, business/production
adequacy, requirements intent fidelity, decision packet human adoption,
consumer validation replay inside the pack; extraction fidelity is
`unsupported`. The consumer never adopts producer-side opt-ins: the lane
validates the no-opt-in deterministic artifact, and a vendored report
recording a producer opt-in fails closed.

## Boundaries

A fully internally consistent producer fabrication passes the digest layer —
`verified` here means the report is an honest function of the pinned bytes
plus honestly bounded taxonomy, nothing more. Producer honesty is constrained
only by independent consumer re-derivation of content (the other consumer
lanes), never by this lane alone. This lane is additive: it does not replace
the readiness re-checks, and it never upgrades readiness, approval,
correctness, adequacy, or semantic equivalence.
