# payment_ledger L2 accept consumer independent re-check — 2026-12-05

This lane re-checks the real payment_ledger L2 `accept` application published by mumei-demo#581 at merge commit `5995efea874603ca9b1b39a1fe34025f5642684a`. It is a sequential application: the before state is the payment P1 post-application surface at mumei-demo#578 merge commit `99cbae78f0d60d06b158b7542b2c223e19efacb7`, not the original pre-P1 state. Producer bytes are vendored under `evidence/decision-application-payment-l2/`; producer code is never imported or executed.

The target event record is the retrieval-recorded GitHub issue-comment evidence for `https://github.com/mumei-lang/mumei-demo/issues/575#issuecomment-7412894255`, whose body sha256 recomputes to `04433172a553233dc928e17fa289a2511bf88a493430169d0b08f3c486c375b8`. Retrieval-recorded evidence is producer-declared acquisition evidence only.

## Verified surface

`scripts/recheck_decision_application.py` validates the vendored lane with outcome `verified` and 42 checks. In addition to the common strict JSON, exact event/actor/body/URL, packet, policy, revalidation, pack, readiness, and consumer-rederived trust cascade checks, this lane verifies the L2-specific accept variant:

- the consumer-pinned `accept_transformation_variant` is exactly `business_decision_only`; unknown or malformed variants fail closed
- the exact v0 command shape has no hidden fields and no declared cross-row effects
- L2 has no `decision` field before or after; the canonical transformation must not add one
- exactly L2 `status` and `business_decision` may change, with exact canonical DECIDED wording that explicitly denies adequacy
- `document_field_changes` must be empty and `evidence_boundary` remains byte-invariant because it was already scoped by P1
- applying only the canonical L2 row byte substitution to the before requirements reconstructs `requirements.after` byte-for-byte; every non-target row, undeclared L2 field, and top-level document byte is invariant
- before requirements bytes equal the pinned P1 `requirements.after.json` bytes, and reversing the L2 row transformation reconstructs that P1-after state byte-for-byte
- declared row/document changes exactly match the independently reconstructed variant surfaces
- traceability divergence is exactly REQ-L2 status plus requirements digest re-pin; reqlinked-validation divergence is exactly REQ-L2 traceability status plus traceability digest re-pin
- packet retirement is acquisition-derived merge-tree absence evidence for `decision_packets/L2.json` and `L2.md`

## Not established / boundary

This re-check establishes internal consistency and digest integrity of the vendored evidence chain only. It never establishes external event authenticity, approval, business approval, correctness, adequacy, production suitability, implementation correctness, live defect detection/rejection, or semantic equivalence. Revalidation measured+success is finite verifier-output evidence about pinned copied spec bytes, not verifier correctness. No producer-authored migration trust report byte surface is committed in the merge-main tree, so trust validation is independent consumer re-derivation rather than object equality against a producer report. Packet retirement is tree-absence evidence, not proof of producer runtime enforcement.

## Negative coverage

`tests/test_payment_l2_consumer_recheck.py` covers the positive lane plus unknown transformation variant, forbidden decision-field addition, nonempty document changes, evidence-boundary edit, hidden non-target/target-row/top-level edits, sequential-anchor mismatch, noncanonical wording, declaration drift, hidden traceability/validation edits, wrong actor, tampered body sha, stale packet reference, missing measured-success revalidation, unretired packet, and wrong pack/trust digests. Existing easter3, ymd2ord R11, payment P1, reformulate, iteration-2, and migration trust regressions remain registered in the consumer-semantics CI lane.
