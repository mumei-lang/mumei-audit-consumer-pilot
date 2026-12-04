# Consumer independent re-check of real retrieval-recorded decision evidence — consumer#100 (stays OPEN)

Date: 2026-12-04.

## What this slice establishes

The FIRST real externally-sourced human decision evidence chain
(mumei-demo#561 issuecomment-7405836083 — lane real_migration_easter3,
requirement R2, decision accept, actor AkiraTamai) was vendored byte-exact
from mumei-demo's retrieval-recorded evidence and independently re-validated
through consumer-owned machinery: `verified` with
`packet_binding_source: consumer_derived`.

Consumer-independent checks performed (never executing producer validation):
strict JSON, schema, actor vs pinned policy + never-authorized patterns,
closed decision vocabulary, command lane/requirement exact-match vs packet,
hidden cross-row scan, laundering vocabulary scan, packet state, digest
recomputation of all inputs, canonical URL shape.

## Design fix in this slice: packet binding source semantics

The validator previously required producer-embedded `packet_binding` — a
fixture-shape bias. The live retrieval machinery never embeds binding
(retrieval is retrieval-only); the producer's ingestion derives binding at
validation time. The consumer now mirrors that semantics honestly:

- embedded binding present → exact match required, mismatch fails closed,
  source `producer_embedded`
- embedded absent + retrieval-recorded → consumer independently derives the
  digest from vendored packet bytes, source `consumer_derived` — consumer
  recomputation, NEVER a producer claim
- embedded absent + fixture/test record → fail closed

## Boundary — unchanged

`verified` means internal and digest-wise consistency of the vendored chain
ONLY. Retrieval metadata evidences the acquisition process, never that
GitHub or the human actually produced the content. The decision is a
business/domain decision record — never approval, correctness, adequacy, or
semantic equivalence. Fixture records remain `fixture_only_validated`.

**consumer#100 stays OPEN**: this validates one vendored real chain's
internal consistency. It does not establish the end-to-end consumer re-check
of the applied lane evidence (trust-report re-vendoring cascade), and no
real migration row closure depends on it.
