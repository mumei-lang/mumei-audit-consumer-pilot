# ymd2ord R11 narrow_domain consumer independent re-check — 2026-12-04

This lane re-checks the real ymd2ord R11 `narrow_domain` application published by mumei-demo#579 at merge commit `cc6fd16de6c1997e781cfcd94d0d740c45f56410`. The consumer did not implement the producer application and does not import or execute producer code. Producer bytes are vendored under `evidence/decision-application-ymd2ord-r11/` and pinned byte-for-byte in `PINNED_SOURCE.json`; pre-decision before-state bytes are pinned separately at the immediate pre-merge main revision `b278457`.

The target event record is the retrieval-recorded GitHub issue-comment evidence for `https://github.com/mumei-lang/mumei-demo/issues/572#issuecomment-7412885618`, whose body sha256 recomputes to `8cbfc67ec6f7d837c6f4749630f8a04b04d4ce2a690170bd70765b1015c4bd99`. Retrieval-recorded evidence is producer-declared acquisition evidence only: the consumer verifies internal consistency and digest bindings, never that GitHub, the API, or the human actually produced the external event.

## Verified by the consumer re-check

`python3 scripts/recheck_decision_application.py` generalized machinery validates the vendored lane with outcome `verified` and 42 checks. The machine-verified surface is:

- strict JSON parsing with duplicate-key rejection across vendored JSON artifacts
- event schema, actor presence, well-formed issue-comment URL, exact URL/body-digest/actor binding to the consumer-pinned target event, command schema/lane/row/decision binding, and retrieval-recorded acquisition-only classification
- application lane/row/decision binding, event-record digest binding, actor-policy digest binding, and actor `AkiraTamai` membership in the vendored authorized actor policy
- consumed packet lane/row/pending-state targeting plus exact digest/path/presence binding of its validation, requirements, traceability, README, and scenario references against independently vendored pre-decision bytes
- packet retirement as acquisition-derived merge-tree absence evidence: neither `decision_packets/R11.json` nor `R11.md` remains in the vendored post-merge tree listing, while the consumed packet bytes are pinned separately
- before/after requirements differ exactly in R11 `needs_review` → `formalized`; no hidden cross-row status or content edit; the live post-decision requirements bytes are byte-identical to `requirements.after.json`
- frozen post-epoch traceability bytes are byte-identical to the independently vendored pre-decision traceability bytes; the frozen→live divergence is exactly the REQ-R11 status transition plus the `provenance.requirements_sha256` re-pin, with no hidden linked-clause or metadata edit
- the v1 command shape and domain restriction shape are exact; `year >= 1970` is already an exact top-level conjunct of the target requires clause, so the independent mechanical recomputation is `confirmatory` and the after-spec bytes must be unchanged
- application `spec_edit.mode` and atom agree with the consumer recomputation; `spec_sha256` recomputes to the vendored after-spec bytes; `spec_unchanged` matches the before/after byte comparison
- revalidation evidence is present as `status: measured` with verifier status `success`; status formalization is not accepted from a confirmatory narrow without that measured-success surface
- readiness input digests, evidence-pack content-identity digests, and the pack requirements pin recompute to vendored bytes
- the consumer-rederived migration trust-report digest cascade for this lane has no failed digest edge and no unclassified artifact kind; this required adding the new frozen traceability artifact kind to the consumer-pinned taxonomy
- no approval/correctness/adequacy upgrade vocabulary appears in machine status surfaces; approval stays `unreviewed`

## Independent narrow_domain judgment boundary

The consumer judgment that `year >= 1970` is already exact is syntactic confirmatory agreement only: exact top-level conjunct placement in the vendored requires clause and byte-level mechanical recomputation. It is not a solver implication proof, not domain adequacy, not correctness of the narrowing, and not semantic equivalence. The measured-success revalidation surface is finite verifier-output evidence about the pinned copied spec, never correctness evidence.

## Not established / unverified

- external authenticity or existence of the GitHub event beyond the pinned retrieval-recorded acquisition chain
- human approval, business approval, correctness, adequacy, production suitability, implementation correctness, live defect detection or rejection, and semantic equivalence
- solver-level implication between the domain restriction and the broader contract; only syntactic exact-conjunct confirmation is claimed
- the producer's verifier semantic judgment; the consumer validates the presence and digest binding of measured-success revalidation evidence, not the verifier's correctness
- a producer-authored migration trust report byte surface, because no such report is committed in the merge-main tree; the trust cascade here is independent consumer re-derivation from vendored evidence bytes, not object equality against a producer report
- producer-side enforcement mechanics beyond what is visible in the vendored bytes; packet retirement is acquisition-derived tree absence evidence, not proof of producer runtime behavior
- payment ledger, P1/P2, weekly observation, sigsum, and unrelated decision lanes are untouched

## Negative coverage

`tests/test_ymd2ord_r11_consumer_recheck.py` covers the positive vendored lane plus tampered body digest, wrong actor, stale packet digest reference, hidden linked-clause edit, frozen encoding mismatch, frozen added-key mismatch, extra traceability divergence, missing measured-success revalidation, spec change under confirmatory narrow, unretired packet, wrong pack digest, and wrong trust/readiness input digest. Existing easter3 decision-application, narrow_domain, reformulate, iteration-2, and migration trust regressions remain in the consumer-semantics CI lane.
