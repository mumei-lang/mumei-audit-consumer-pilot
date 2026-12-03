# Live consumer validation of the requirement-linked validation artifacts

`scripts/recheck_reqlinked_validation.py` validates the regenerated
requirement-linked spec-validation artifacts (`*_reqlinked.json`) from
`mumei-demo`'s real migration lanes, vendored byte-for-byte under
`evidence/reqlinked-validation/` at the producer commit recorded in
`evidence/reqlinked-validation/PINNED_SOURCE.json` (consumer-pilot#73;
producer chain: mumei-demo#521 additive regeneration, #525 provenance
relabeling).

Producer scripts are never executed consumer-side. The vendored bytes are
untrusted producer output validated against the pre-pinned consumer semantics
(consumer-pilot#67/#68 roll-up, #71 regeneration provenance).

## What this validates

- schema shape and structural consistency of each lane's reqlinked artifact
  (status/basis vocabulary, summary consistency, no laundering of warnings
  into clean statuses);
- regeneration provenance: kind `regeneration_with_traceability`, post-hoc
  contemporaneity class (never contemporaneous), digest-bound inputs with
  stable repo-relative paths — absolute and traversal paths fail closed;
- digest binding resolution: every provenance input's pinned sha256 is
  recomputed against the vendored input bytes (spec, traceability, original
  validation). A mismatch is an evidence-chain inconsistency;
- requirement roll-up consistency, including dangling-link fail-closed
  behavior and the rule that empty linked atoms stay `not_established`;
- cross-pin: the artifact's own digest must match its entry in the vendored
  producer evidence pack;
- vendoring-record integrity: every file in `PINNED_SOURCE.json` must digest
  to its recorded sha256, so the consumer knows exactly which producer
  commit and artifact bytes were consumed.

## What this never establishes

Internal consistency only. This harness never establishes approval of any
requirement, host semantic equivalence, business domain adequacy,
correctness of the validated contract, independent solver evidence, or
contemporaneity of the validation. `approval_state` values in the artifacts
are producer-declared mirrored metadata in both directions — the report
mirrors them and infers nothing from them, before or after any producer
relabeling.

## Refreshing the vendored bytes

When the producer regenerates the artifacts, re-vendor byte-for-byte from a
recorded producer commit: copy the three lane artifacts, their digest-pinned
provenance inputs, and the lane evidence packs into the mirrored layout,
then regenerate `PINNED_SOURCE.json` with the new commit and digests. Never
edit vendored bytes in place — a digest mismatch must fail, not be repaired.
