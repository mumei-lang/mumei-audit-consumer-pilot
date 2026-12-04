# Unified semantic trust rollup — semantics and coverage limits

consumer-pilot#102 first slice: a machine-readable rollup that separates
what the consumer independently re-derived from what remains
producer-declared, assumed, or not established.

## What the rollup consumes

Only machine-readable outputs of consumer lanes: the migration trust
report recheck lane's additive per-lane semantic export
(`mumei-audit-consumer-pilot.lane-semantic-export/v0`) and the one-command
unified runner's lane outcomes. No producer code is imported or executed;
no network.

## What the classifications mean

- `independently_rederived` counts digest-layer edges the consumer
  recomputed byte-exactly from vendored evidence. This is content identity
  of bytes — never semantic correctness of content.
- `producer_declared_present` lists semantic edges whose content the
  producer asserts. They remain producer-declared even when the digest
  identity of their carrier bytes holds — pinning bytes never upgrades
  meaning.
- `assumed_correspondence_present` lists edges that assume two artifacts
  correspond; visibly assumed, never silently treated as established.
- `not_established_edges` enumerates links the evidence does not
  establish — enumerable machine-readably, never hidden.
- `semantic_coverage: not_established` means the lane exposes no
  edge-level semantic export. A `verified` lane outcome does not change
  this: outcome verification is internal consistency of vendored bytes,
  orthogonal to semantic strength.

## Current coverage limits

Only the migration trust report lane exposes edge-level semantics today;
the three migration lanes classify as `established` for rollup coverage.
The other 12 registered lanes are enumerated explicitly as uncovered —
their coverage is `not_established` regardless of outcome, never zero and
never inferred stronger. Digest-layer independence is exclusively
`content_identity` in practice: `finite_observation`,
`translation_validation` and `semantic_equality` appear in the vocabulary
with explicit zero denominators but no current independent establishment.

## Boundaries

No single score exists anywhere in the artifact. Retrieval, packaging,
signatures and timestamps are never semantic correctness evidence. The
rollup does not weaken any lane's fail-closed behavior: it consumes lane
outputs, and taxonomy drift in them fails the rollup closed.
