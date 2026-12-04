# narrow_domain consumer independent recomputation — 2026-12-04

Preparation machinery for future narrow_domain application lanes (first
candidate: R11) against the mumei-demo#571 merged surface. Synthetic fixtures
only — no real narrow_domain decision exists and none was retrieved or applied.

## What the consumer independently verifies for a narrow_domain lane

- **v1 command shape**: keys exactly v0 + `domain_restriction`; decision exactly
  `narrow_domain` — any other decision under v1 is a schema/decision mismatch
  failing closed; narrow_domain under a non-v1 schema fails closed
- **domain_restriction exact shape**: keys exactly {atom, clause_type,
  parameter, added_constraint}, all non-empty strings, clause_type exactly
  "requires", parameter must appear as a token inside added_constraint —
  cross-field contradiction fails closed. Independently re-implemented in
  `scripts/narrow_domain_independent.py` from the public merged rules — never
  imported or executed producer code
- **independent spec recomputation** from vendored before/after spec bytes:
  (a) strengthened — the after bytes must be exactly the mechanical splice
  `old_requires && (added_constraint)`; (b) confirmatory — constraint already an
  exact top-level conjunct (depth-aware splitting, whitespace-insensitive exact
  comparison), after bytes byte-identical to before; (c) everything outside the
  target requires clause byte-invariant — proven by the byte-exact full-text
  comparison itself; (d) unknown/ambiguous atom or unlocatable clause is never
  guessed
- **mode agreement**: application `spec_edit.mode` must match the independent
  recomputation — mismatch is `failed`; an application claiming a narrowing
  mode while the atom is not unambiguously locatable in the vendored before
  bytes is a contradiction and fails closed; recomputation impossible without a
  contradictory claim degrades the lane to `not_established`, never failed-but-unproven
- **revalidation binding**: `spec_sha256` recomputes to the vendored after-spec
  bytes and `spec_unchanged` must equal the before/after byte comparison —
  finite verifier output remains internal-consistency evidence only, never
  correctness

## What is still not verified

- adequacy/correctness of the narrowing itself — the machinery checks exact
  mechanical application only; whether a constraint is a *good* narrowing is
  the human decision's business/domain content, never machine evidence
- external truth of the decision event (retrieval-recorded remains
  producer-declared acquisition evidence only); no live retrieval
- the pass-gate verifier outcome — the consumer verifies digest bindings of the
  revalidation evidence, not the verifier's semantic judgment
- reformulate decisions remain out of scope (producer slice 2)

## easter3 regression invariance

The accept lane (v0) emits exactly the same 31-check surface with byte-identical
boundary wording — narrow checks appear only when the vendored command decision
is narrow_domain, and the revalidation check keeps its accept-lane form unless
the narrow path is active. Verified by the unchanged regression test.
