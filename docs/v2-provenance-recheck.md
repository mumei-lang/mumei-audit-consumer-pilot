# Independent consumer re-check of v2 verifier provenance (consumer-pilot#89)

## What the consumer establishes — and what it never does

mumei-agent#1598/#1599 epistemically typed verifier provenance in replacement
escape/witness evidence: binary facts (`mumei_bin_present`, `mumei_bin_sha256`,
`mumei_bin_resolved_path`) are `established`; the path-layout-derived source commit
is `inferred`, never a trust root. This consumer slice demonstrates the boundary
survives vendoring: the re-checker validates the exact v2 structure from untrusted
bytes with logic re-implemented consumer-side — no producer import, no producer
execution.

## Evidence refresh

The vendored multi-round pack was re-vendored from mumei-agent `074a1316`
(post-#1599). Regeneration is byte-identical to the previous vendored bytes except
`created_at` — verified independently — because deterministic replay never executes
the verifier-provenance code path. Escape/witness additive evidence in this pack
remains honestly `not_applicable`; the pin records this openly. Judgment call:
since the replay path cannot exercise provenance, the v2 boundary validation is
implemented as a structural scan over all vendored bytes plus fixture-driven
negative tests, and the positive control is the vendored honest absence.

## Validation added to `recheck_multi_round_measurement.py`

1. `validate_v2_provenance` — independent structural validator: exact typing schema,
   established/inferred blocks with exact key sets, strict-bool presence, 64-hex or
   honest `not_established` digest, exact pinned inference-ceiling text, concrete
   commit requires exact `inferred_from_binary_path_layout` basis, upgraded tokens
   (`verified`/`trust_root`/`trusted`/`attested`/…) rejected.
2. `scan_for_provenance` — walks the whole report: any `verifier_provenance` block
   must be exact v2; any flat v1-shaped keys (`mumei_bin_present`/`mumei_source_commit`
   un-nested) are schema drift and fail closed. Absence is honest — the scan never
   fabricates presence.
3. Applicability honesty strengthened: `additive_evidence_applicability` must
   explicitly cover both `escape_evidence` and `witness_evidence` with the canonical
   `not_applicable` label (exact label or label-plus-explanation). Meaning is never
   inferred from token substrings: any value containing `produced` is rejected
   regardless of negation words, and a merely-containing-`not_applicable` substring
   or glued suffix never qualifies — closing the
   `not_applicable wording but produced anyway` laundering gap.
4. `outcomes.provenance_present` (count) is separated from `outcomes.provenance_boundary`
   (three-way): zero provenance blocks observed → `not_applicable` (a finite negative
   observation — "nothing malformed was found" — is never an established boundary,
   and this pack generates no verifier provenance at all); blocks present and all
   valid → `established`; any malformed → `not_established`. `not_applicable` never
   collapses into the established vocabulary.

## Negative tests (`tests/test_recheck_multi_round_measurement.py`, 20 new)

- flat v1 provenance: rejected both directly and nested inside the report;
- concrete commit without exact inferred basis: rejected as trust-root-shaped;
- upgraded labels (`verified`, `trust_root`, `trusted`, `attested`) and upgraded
  extra keys: rejected;
- missing established/inferred blocks, missing keys in either, weakened ceiling,
  non-bool presence, non-hex digest, wrong typing version: all rejected;
- positive controls: valid v2 accepted (directly and embedded in a report row),
  vendored honest-absence pack validates clean, byte-level `provenance_boundary`
  outcome flips correctly under mutation;
- applicability honesty: dropping either key or dishonest wording detected.

## What is never established here

Approval, correctness, adequacy, business suitability, semantic equivalence,
defect detection, verifier reproduction (deterministic replay — nothing to
reproduce), producer internal correctness beyond round-level structural
cross-checks. Absence of escape/witness evidence is `not_applicable`, never zero,
never strength.
