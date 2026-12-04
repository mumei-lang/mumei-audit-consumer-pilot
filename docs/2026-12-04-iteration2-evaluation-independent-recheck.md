# iteration-2 evaluation plan/report independent re-check — 2026-12-04

Consumer-side preparation machinery for future iteration-2 replacement
measurement evidence against the mumei-demo#576 merged surface. Synthetic
fixtures only — no real iteration-2 candidates or outcomes exist.

## What the consumer independently verifies

`scripts/iteration2_evaluation_independent.py` re-implements the merged
mechanical rules without importing or executing producer code:

- **plan digest recomputation**: canonical bytes are SHA-256 over UTF-8 JSON
  with sorted keys, compact separators, and the embedded `plan_digest` field
  excluded — stale or malformed embedded digests fail closed
- **report binding**: `evaluation_plan_digest` must recompute to the frozen
  plan's canonical bytes — binding proves only that the report claims the
  same plan bytes, never semantic appropriateness or pre-outcome freeze
- **exact shape**: plan/cohort/classification/vacuity/digest-manifest/
  negative-control/invalidation surfaces validated exact-keys fail closed
- **cohorts**: overlap across training/confirmatory/held_out/auxiliary fails;
  empty keys fail; row-level AND distinct-defect denominators must recompute
  exactly from keys; baseline labels must exactly cover keys with verbatim
  outcome vocabulary (proven/refuted/inconclusive) and verbatim booleans
- **classification**: decision table must define every frozen classification
  exactly once; unknown classifications fail; not_established rules required;
  bare buggy_outcome/fixed_outcome prohibition in report rows required
- **merged outcome prohibition**: merged outcome fields prohibited anywhere
  in the plan; bare outcome fields outside cohort baseline_labels fail
- **vacuity**: control failure fixed as not_established; resolution promotion
  prohibited must be true
- **digest manifest**: unsafe paths rejected (absolute, backslash, ..),
  duplicates fail, candidate-bytes manifest_reference must have a matching
  artifact entry with matching digest and byte count
- **outcome-blind admission record**: candidate exact shape (params/types
  verbatim agreement, no duplicate params), candidate digest recomputation
  binding, policy binding against the frozen generation policy, witness
  diagnostic vocabulary (retained/excluded/unknown) — evidence_class must
  remain caller_supplied_pre_execution_diagnostic_unverified, never upgraded
- **strict JSON**: duplicate object keys and non-finite numbers rejected

## Not verified — never claimed

candidate semantic adequacy, domain-decision legitimacy, correctness,
approval, semantic equivalence. Witness diagnostics are caller-supplied
unverified pre-execution evidence: requires satisfiability and separation
capability are never claimed even when status is retained. semantic_adequacy
must stay not_evaluated; separation_capability must stay not_claimed.

## Regression invariance

Entirely additive module — no existing lane touched. easter3 31-check
surface, narrow synthetic, and reformulate machinery byte/semantics
invariant.
