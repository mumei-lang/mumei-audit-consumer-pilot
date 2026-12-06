# Lean structural lemma lane phase-2 design proposal

Date: 2026-12-06
Status: docs-first design only; implementation target is `mumei-lang/mumei-lean`, not this consumer repository

## Boundary

This document proposes how to extend mumei-lean phase-1 structural lemmas (`subst_eval_invariant`, `subst_congr`, `render_injective`, `rendered_digest_stable`) beyond the current binder-free natural-number arithmetic fragment. It does not implement proofs, change any verdict, or claim production translator correctness, soundness, semantic equivalence, approval, defect absence, or outcome quality. v0.7.4 readiness only.

## Phase-1 baseline to preserve

Phase 1 is intentionally audit-only and narrow:

- fragment: constants, string-named variables, addition, multiplication;
- properties: substitution/evaluation invariance, substitution congruence, injectivity of a model-only renderer, digest stability for equal model-rendered artifacts;
- lane: `audit_only`, separate `structural_lemma_catalog.json`, no effect on `lean_verified` or proof-certificate verdicts;
- production-renderer fidelity remains outside scope.

Phase 2 must not weaken these boundaries or rewrite the v0 catalog in place.

## Recommended next lemma families

| priority | family | concrete first lemmas | rationale | explicit exclusion |
|---|---|---|---|---|
| 1 | Boolean propositional fragment | `subst_eval_bool_invariant`, `subst_bool_congr` | reuses the same substitution model and adds Boolean evaluation without binders | no quantifiers or predicate logic completeness |
| 2 | Comparisons over arithmetic expressions | `subst_eval_cmp_invariant` for equality/order comparisons | connects arithmetic substitution to Boolean truth while remaining binder-free | no arithmetic correctness beyond evaluation semantics |
| 3 | Conditional arithmetic expressions | `subst_eval_if_invariant`, `render_if_injective` | covers a common contract-expression shape and tests renderer extensibility | no capture/renaming claims |
| 4 | Canonical render compositionality | child-render equality implies parent-render equality; malformed/unknown nodes are outside the model | strengthens model-render reasoning without touching production renderer | no digest trust or implementation fidelity |
| 5 | Binder pilot, separately gated | de Bruijn or locally-nameless substitution identity/weakening lemmas | necessary before quantifiers/lambdas, but representation choice is high-risk | do not mix with families 1–4 in one migration |

Families 1–4 are the recommended phase-2 slice. Family 5 should remain a separate phase-3 design decision after representation choice is reviewed.

## Catalog schema extension proposal

Keep `mumei-lean.structural-lemma-catalog/v0` immutable for phase-1 evidence. Add an additive `mumei-lean.structural-lemma-catalog/v1` only when the first phase-2 lemmas exist:

```json
{
  "schema": "mumei-lean.structural-lemma-catalog/v1",
  "catalog_version": "v1",
  "lane": "audit_only",
  "lemmas": [
    {
      "name": "subst_eval_bool_invariant",
      "module": "MumeiLean.StructuralLemmas.Boolean",
      "family": "boolean_substitution",
      "fragment": "binder_free_boolean_over_nat_arithmetic",
      "property": "substitution commutes with Boolean evaluation under the induced environment",
      "kernel_theorem": "MumeiLean.StructuralLemmas.Boolean.subst_eval_bool_invariant",
      "axiom_audit": {"state": "required", "allowed_axioms": []},
      "evidence_state": "kernel_checked"
    }
  ],
  "boundary": "audit-only structural evidence for narrow Lean expression models; never production translator correctness, soundness, semantic equivalence, approval, or outcome-quality evidence"
}
```

Required validation rules for a future v1 catalog:

1. strict JSON, exact keys, no duplicate lemma names or theorem references;
2. every cited module is imported by the umbrella build;
3. every cited theorem exists in the pinned Lean build;
4. `evidence_state` is limited to `kernel_checked`, `not_established`, `outside_scope`, and `stale`;
5. `axiom_audit.state` is `required` for every kernel-checked lemma;
6. catalog versioning is additive; v0 rows remain valid phase-1 evidence and are not rewritten to imply broader scope.

## Axiom-audit compatibility

Phase 2 should add a machine-checkable axiom audit in mumei-lean rather than relying on absence of the strings `sorry`/`axiom` in source. Recommended design:

- after `lake build`, run a pinned audit script that emits `#print axioms` queries for each cataloged theorem in a generated temporary Lean file;
- parse the output fail-closed and compare it with the catalog's exact `allowed_axioms` set;
- preferred phase-2 target is an empty axiom set for these constructive structural lemmas;
- any nonempty result is not automatically invalid, but must be exactly cataloged and remain audit-only;
- audit output records Lean toolchain, module path, theorem name, catalog digest, and build command digest-equivalent inputs where available.

This is an evidence boundary only. A small axiom footprint does not imply production translator soundness.

## Implementation ownership and sequencing

Implementation should occur in `mumei-lang/mumei-lean`, not in consumer-pilot, to avoid overlap with the producer-side bridge owner. Suggested sequence:

1. extend the narrow expression module into a separate Boolean/comparison module without disturbing phase-1 theorems;
2. add phase-2 proofs and wire umbrella imports;
3. add v1 catalog rows only for kernel-checked lemmas;
4. implement the axiom-audit script and wire it into mumei-lean CI;
5. publish an audit-only structural evidence report; no proof-certificate or verdict integration in phase 2.

Consumer-pilot may later validate the emitted catalog/report bytes as structural evidence, but must not execute producer Lean code as part of byte validation.

## Non-goals

No binder/quantifier migration in this phase, no production renderer correctness claim, no digest trust claim, no compiler correctness claim, no semantic-equivalence claim, no proof-certificate acceptance change, and no v1.0 target framing.
