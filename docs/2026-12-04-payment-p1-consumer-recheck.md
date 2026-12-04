# payment_ledger P1 accept consumer independent re-check — 2026-12-04

This lane re-checks the real payment_ledger P1 `accept` application published by mumei-demo#578 at merge commit `99cbae78f0d60d06b158b7542b2c223e19efacb7`. The consumer did not implement the producer application and does not import or execute producer code. Producer bytes are vendored under `evidence/decision-application-payment-p1/` and pinned byte-for-byte in `PINNED_SOURCE.json`; pre-decision before-state bytes are pinned separately at the immediate pre-merge main revision `cc6fd16de6c1997e781cfcd94d0d740c45f56410`.

The target event record is the retrieval-recorded GitHub issue-comment evidence for `https://github.com/mumei-lang/mumei-demo/issues/570#issuecomment-7412877348`, whose body sha256 recomputes to `f3d9351a4238258586cbd597646f0210e36738f4c53773254f00d7f73d761ea5`. Retrieval-recorded evidence is producer-declared acquisition evidence only: the consumer verifies internal consistency and digest bindings, never that GitHub, the API, or the human actually produced the external event.

## Verified by the consumer re-check

`scripts/recheck_decision_application.py` validates the vendored lane with outcome `verified` and 41 checks. The machine-verified surface is:

- strict JSON parsing with duplicate-key rejection across vendored JSON artifacts
- event schema, actor presence, well-formed issue-comment URL, exact URL/body-digest/actor binding to the consumer-pinned target event, exact v0 command key shape with no hidden fields or declared cross-row effects, command schema/lane/row/decision binding, and retrieval-recorded acquisition-only classification
- application lane/row/decision binding, event-record digest binding, actor-policy digest binding, and actor `AkiraTamai` membership in the vendored authorized actor policy
- consumed packet lane/row/pending-state targeting plus exact digest/path/presence binding of validation, requirements, traceability, README, and scenario references against independently vendored pre-decision bytes
- packet retirement as acquisition-derived merge-tree absence evidence: neither `decision_packets/P1.json` nor `P1.md` remains in the vendored post-merge tree listing, while the consumed packet bytes are pinned separately
- post-decision lane requirements bytes are byte-identical to `requirements.after.json`
- the accept transformation is independently reconstructed consumer-side, not trusted from application declarations: exactly P1 `status`, `decision`, and `business_decision` may change, with exact canonical business/domain-record wording; exactly the document `evidence_boundary` may change from the unscoped canonical fragment to the scoped `rows still recorded open/pending` fragment; applying those byte substitutions to the before requirements reconstructs the after requirements byte-for-byte
- consequently every non-target row, every undeclared P1 field, and every other top-level document field/byte is invariant; hidden row content, hidden target-row content, and hidden top-level edits fail closed
- declared `row_field_changes` and `document_field_changes` exactly match the independently reconstructed canonical transformation surfaces; row declarations carry full field values, the document declaration carries the exact changed fragment, and byte reconstruction verifies the full enclosing document field plus all surrounding bytes. Declarations are checked evidence, never the basis of verification
- traceability content divergence is exactly REQ-P1 `needs_review` → `formalized` plus the `provenance.requirements_sha256` re-pin; hidden linked-clause or metadata edits fail closed
- reqlinked validation content divergence is exactly REQ-P1 traceability status plus the traceability digest re-pin; hidden validation or metadata edits fail closed
- revalidation evidence is present as `status: measured` with verifier status `success`, and `spec_sha256`/`spec_unchanged` recompute against the vendored unchanged contract bytes
- readiness input digests, evidence-pack content-identity digests, and the pack requirements pin recompute to vendored bytes
- the consumer-rederived migration trust-report digest cascade for this lane has no failed digest edge and no unclassified artifact kind
- no approval/correctness/adequacy upgrade vocabulary appears in machine status surfaces; approval stays `unreviewed`

## Canonical accept boundary

The consumer canonical transformation is deliberately narrow. It does not decide whether accepting P1 was correct or adequate. It only recognizes the byte-level record transformation needed so a formalized row does not still say OPEN/pending: exact decision wording binding the event URL as a business/domain decision record, exact DECIDED wording that explicitly denies adequacy, and exact evidence-boundary scoping to rows still open/pending. Any other requirements-byte change fails closed.

## Not established / unverified

- external authenticity or existence of the GitHub event beyond the pinned retrieval-recorded acquisition chain
- human approval, business approval, correctness, adequacy, production suitability, implementation correctness, live defect detection or rejection, and semantic equivalence
- the producer's verifier semantic judgment; the consumer validates the presence and digest binding of measured-success revalidation evidence, not the verifier's correctness
- a producer-authored migration trust report byte surface, because no such report is committed in the merge-main tree; the trust cascade here is independent consumer re-derivation from vendored evidence bytes, not object equality against a producer report
- producer-side enforcement mechanics beyond what is visible in the vendored bytes; packet retirement is acquisition-derived tree absence evidence, not proof of producer runtime behavior
- payment rows P2/P6/P7/L2/L3/L5/L6 and future decision lanes remain untouched as decisions; only their bytes are checked for invariance or digest cascade consistency in this lane

## Negative coverage

`tests/test_payment_p1_consumer_recheck.py` covers the positive vendored lane plus tampered body digest, wrong actor, stale packet digest reference, hidden non-target row edit, hidden undeclared P1 field edit, hidden top-level document edit, noncanonical decision/business/evidence-boundary wording, declared row/document drift, hidden traceability linked-clause edit, hidden reqlinked-validation edit, missing measured-success revalidation, contract/spec digest drift, unretired packet, wrong pack digest, and wrong trust/readiness input digest. Existing easter3, ymd2ord R11 narrow_domain, reformulate, iteration-2, and migration trust regressions remain in the consumer-semantics CI lane.
