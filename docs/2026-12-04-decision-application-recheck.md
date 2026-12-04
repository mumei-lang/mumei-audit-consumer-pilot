# Independent consumer re-check: easter3 R2 decision-application chain — 2026-12-04

Lane `decision-application-easter3-r2` (consumer-pilot#100), vendored at
mumei-demo#567 public head `274ebc25723447d3361aaa400d4ccf27877f6f9b`
(pre-merge pinned review surface) plus the pre-decision base revision
`18c011f059399e9cfe6a189e8174f1d10a1dd5fe` for the independent before/after diff.

## What the lane verifies independently

31 fail-closed checks across: pin integrity; strict JSON/no duplicate keys;
event record internal consistency (URL shape, recomputed body digest, strict
decision-command parse targeting lane/row with canonical decision); actor
policy digest binding and authorized-actor membership; application artifact
digest bindings re-computed from vendored bytes; revalidation spec identity
against the vendored contract bytes; the independent before/after requirements
diff (exactly the R2 needs_review→formalized transition, hidden cross-row
effects fail closed — the before bytes come from the pre-decision base
revision, never producer text); byte-identity of lane requirements and the
application after-state; traceability mirror agreement with approval never
upgraded; the pack content-identity cascade and readiness input digests
recomputed against vendored bytes; consumed packet targeting; and a laundering
scan of machine status surfaces.

## What this establishes

Internal consistency and digest integrity of the producer-published evidence
chain under independent consumer re-computation — nothing more.

## What remains unverifiable

- retrieval-recorded evidence is producer-declared acquisition evidence only:
  whether GitHub, the API, or the human actually produced the content is not
  established without live external retrieval or stronger transparency evidence;
- packet retirement enforcement is producer machinery — the consumer verifies
  consumed-packet targeting, not the retirement mechanism itself;
- approval, correctness, adequacy, business suitability, detection, and
  semantic equivalence are never established by this lane in either direction.

## Fixture-cap distinction

This lane examines a retrieval-recorded chain pinned at a public PR head —
distinct from fixture-capped rehearsal evidence, but equally not external-truth
evidence. The report carries `packet_binding_source` and `chain_binding_basis`
explicitly so consumers never conflate the two.

## Closure condition — RESOLVED 2026-12-04

mumei-demo#567 merged (merge commit `64d9e5cfa17eff9604b3b4b12eb79944aea9ead3`).
Byte-identity independently verified: all 16 vendored files are byte-identical
to the merged content on mumei-demo main, evidenced by unchanged per-file
sha256 digests (the merge commit is traceability metadata, never the
evidentiary basis — content bytes are). PINNED_SOURCE reclassified from
pre-merge candidate surface to final merged surface. Independent re-check
re-run against the final surface: 31/31 checks pass, lane verified, unified
recheck 13/13 required lanes verified.
