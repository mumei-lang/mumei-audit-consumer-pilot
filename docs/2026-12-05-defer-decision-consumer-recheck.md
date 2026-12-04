# Defer decision application consumer re-check v1

Date: 2026-12-05
Scope: consumer-pilot only; mumei-demo#585 rehearsal structure; no real P6 decision application.

## What is vendored

`evidence/defer-decision-application-payment-p6-rehearsal/` pins the mumei-demo merge commit `ebf1861d1517bce9178a8987a2967b72505ce442` lane bytes, P6 packet, actor policy, and synthetic rehearsal event fixture. Producer-sourced entries record both sha256 and git blob object IDs; the consumer recomputes both. Git blob identity is content addressing (`blob <len>\0<bytes>`), not semantic truth.

Because no real P6 decision comment exists, there is no producer application artifact to vendor. `application.synthetic.json`, `requirements.before.json`, and `requirements.after.json` are explicitly consumer-constructed structure fixtures that mirror the mumei-demo#585 defer artifact shape. They are marked synthetic in the pin boundary and must never be cited as a real decision record.

## Independent checks

`scripts/recheck_defer_decision_application.py` performs fail-closed checks without importing or executing producer code:

- strict JSON with duplicate-key rejection
- vendored sha256 pins and producer git blob object IDs
- exact synthetic event URL/body sha256/actor binding and exact v0 defer command shape
- decision `defer`, empty `affected_rows`, target lane/row, actor policy membership
- live packet schema/state/lane/row binding and requirements digest binding
- application schema, report-only copied-lane status, event/policy digest bindings
- packet disposition exactly `retained_open`; consume/retire/supersede vocabulary fails
- target-row status non-transition and before/after requirements byte identity
- readiness before/after open rows unchanged and equal to independently parsed open rows
- revalidation measured+success with per-file digest binding to vendored `payment_ledger.mm`
- `copy_mutation_proof` input/after full manifests independently diffed; declared `files_changed` and `copy_additions` must match the consumer recomputation and be empty
- manifest entries must exactly match the independently vendored lane file bytes
- producer-local self-check wording must remain present and is never promoted to consumer-independent verification
- defer semantics must exactly match the canonical business/domain-record boundary, and application provenance/classification must remain explicitly synthetic with no real-occurrence claim

The positive bundle currently verifies with 25 checks. Negative tests cover pin and git-object tampering, duplicate keys, wrong actor, non-defer or malformed command, smuggled affected rows, hidden requirements mutation, status-transition claims, changed readiness rows, manifest/diff tampering, self-check overclaiming, consumed disposition, revalidation failure/digest tampering, and packet retirement. Existing easter3/R11/P1/L2 generalized decision re-check regressions are exercised in the same test module.

## Boundaries

This machinery validates internal consistency and digest integrity of a defer application artifact structure. It does not establish that any external event occurred, that a real P6 decision exists, or that the decision is correct, adequate, approved, or semantically equivalent. It also does not execute the producer pipeline; the consumer recomputes artifact-internal evidence and manifest diffs from pinned bytes. A future real P6 defer application still needs a real qualifying decision event, producer application evidence, and a separately vendored consumer re-check lane.
