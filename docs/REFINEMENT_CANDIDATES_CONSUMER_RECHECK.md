# Live consumer validation of the refinement-candidate artifacts

`scripts/recheck_refinement_candidates.py` validates the deterministic
refinement-candidate artifacts (`spec_refinement_candidates.json`) from
`mumei-demo`'s real migration lanes, vendored byte-for-byte under
`evidence/refinement-candidates/` at the producer commit recorded in
`evidence/refinement-candidates/PINNED_SOURCE.json` (consumer-pilot#74;
producer chain: mumei-demo#531/#536).

Producer scripts are never executed consumer-side. Validation applies the
pre-pinned consumer semantics (consumer-pilot#69/#70) end-to-end to the real
bytes: schema and candidate-kind vocabulary, fabricated-clause-text
prohibition, digest-bound input resolution against vendored bytes, stable
repo-relative paths recursively (inputs and every candidate's evidence_refs),
approval state exactly `unreviewed`, trust-boundary negations intact, and
cross-pinning against the vendored producer evidence pack. The vendoring
record itself is validated fail-closed (shape, required coverage, stable
paths, duplicates, digest and size binding).

## What this never establishes

Internal consistency only. Candidates are never adopted rewrites, approval,
correctness, business adequacy, intent fidelity, extraction fidelity, or
semantic-equivalence evidence. Generation is deterministic proposal
generation only — nothing here is or produces an LLM-generated replacement
draft or clause text. Empty candidate lists are explicit absence of
evidence-backed signals, never proof that no issues exist.

## Refreshing the vendored bytes

Re-vendor byte-for-byte from a recorded producer commit and regenerate
`PINNED_SOURCE.json`; never edit vendored bytes in place.
