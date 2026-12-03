# Decision-packet approval vocabulary hardening (consumer-pilot#91)

## Problem

A packet could remain `state: pending_human_decision` while carrying a machine-readable
approval surface: `approved: true` as a top-level key was in neither
`FABRICATED_DECISION_KEYS` nor `STATUS_SURFACE_KEYS`, and decision-surface keys
escaped rejection when their value was not a string. Same laundering class as the
producer-side hardening in mumei-demo#546/#547.

## Boundary decisions (documented per issue requirement)

1. **Approval-shaped keys rejected recursively, token-inclusion based.** Keys are
   normalized (camelCase→snake, lowercase, separator split) and any segment containing
   a decision/approval-shaped token (`approval`/`approved`/`accepted`/`rejected`/`decided`/
   `adopted`/`decision`/`outcome`/`verdict`/`resolution`/`signoff`) fails closed — exact-list
   matching is launderable through affixes (`approved_by`), casing (`approvalStatus`),
   separators, and nesting (`meta.decision`), all reproduced and pinned by negative tests.
   Negated forms (`unapproved`) fail closed too: a review-preparation packet is never
   decision evidence in either direction. The one canonical exception is the
   top-level, case-sensitive exact key `decision_question` — the schema-pinned name of
   the question being prepared, never a decision surface. A nested
   `meta.decision_question` or case variant `Decision_Question` is not the schema key
   and fails closed; extending the exception requires producer schema change plus
   consumer review, never silent passage. The scan walks the whole packet object tree —
   a key nested inside an innocuous object or list is the same machine-readable claim.
2. **Canonical alternatives unaffected.** `accept`/`reject` appear only as *values* of
   `alternatives[].alternative` — legitimate review options a human may later choose.
   The scan rejects keys, never values, so no false positive is possible; this is
   pinned by an explicit positive test over every vendored packet.
3. **Decision-surface keys rejected at any value type.** Presence of `decision`,
   `outcome`, `verdict`, `resolution`, `status_override` (except the mandatory `state`)
   is rejection regardless of whether the value is a string, object, null, bool or
   number — a non-string value is not an escape hatch.
4. **Unknown top-level keys: bounded tolerance.** Unknown keys are permitted because
   the packet schema is additive-extensible producer-side — rejecting them would make
   forward-compatible additions impossible and would not close any laundering hole,
   since unknown keys are never read as decision evidence by this consumer. The
   boundary is enforced where it matters: an unknown key carrying approval-shaped
   keys nested inside it is rejected by the recursive scan. This trade-off is a
   judgment call; the alternative (reject all unknown keys) was rejected as
   over-blocking with no epistemic gain.
5. **`state: pending_human_decision` stays mandatory** — unchanged; routing and
   preparation are never a human decision.

## Negative tests (`tests/test_recheck_decision_packets.py`, 10 new)

- `approved: true` top-level: rejected, digest-consistent mutation still fails
  content validation (pin layer isolated via repin);
- each approval-shaped key (`accepted`/`rejected`/`decided`/`adopted`/`approval_status`/`human_approval`): rejected;
- nested (`notes.inner.approved`) and list-embedded (`extra[0].approval_status`) laundering: rejected with location;
- non-string decision surfaces (`outcome` object, `decision` null, `verdict` bool, `resolution` int): rejected;
- pre-existing fabricated keys still rejected (regression);
- positive controls: vendored bundle verifies clean; canonical accept/reject alternative
  labels explicitly scanned with zero hits in every vendored packet; innocuous unknown
  key tolerated; unknown key with nested approval rejected.
