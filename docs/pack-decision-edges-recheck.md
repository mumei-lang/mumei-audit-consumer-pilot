# Independent consumer re-check of pack-integrated decision packet edges (consumer-pilot#93)

## Scope and taxonomy

mumei-demo#546/#547 integrated open-row decision packets into evidence packs as
digest-pinned `decision_packet_<rowid>` edges with `evidence_role: review_preparation`.
The pre-existing decision-packets lane validates vendored packet bytes and coverage;
this lane re-checks the **pack edge graph** — a distinct surface — from untrusted
bytes, with an independently written validator. No producer code is imported or
executed. The decision/approval-shaped key scan is shared consumer-side with the
decision-packets lane (`recheck_decision_packets`): both lanes are in the same
consumer trust domain, and duplicating the scanner would invite exactly the drift
the scan exists to prevent — documented as a deliberate choice, not an oversight.

## What is validated

1. open rows independently re-derived from vendored `requirements.json`
   (`needs_review`/`unformalized`), exact-once edge coverage: omitted, closed-row,
   stale, duplicate edges all fail closed;
2. packet sha256 independently recomputed vs edge digest;
3. edge classification honesty: exact `content_identity` ×2, exact
   `review_preparation` role, exact pinned `not_evidence_for` list, no approval-shaped
   vocabulary in the classification surface (the negation list itself is excluded
   from the scan to avoid self-triggering on `resolution`);
4. packet bytes as review preparation only: exact schema, mandatory
   `pending_human_decision`, canonical five alternatives in order, recursive
   token-inclusion decision-key scan;
5. circular-digest resolution is one-way: a packet digest-pinning
   `evidence/pack.json` is structural failure;
6. malformed JSON anywhere (requirements/pack/packet/pin) fails closed into
   problems, never crashes;
7. packet alternatives are exactly the five canonical dict objects in order —
   non-dict or extra items fail closed even with consistent digests;
8. edge path is exactly the canonical lane-relative
   `scenarios/<lane>/decision_packets/<rid>.json` — wrong, missing or
   traversal-shaped paths fail closed;
9. pin integrity is fail-closed via the shared consumer-internal
   `validate_pin_integrity`: exact pin schema, files-entry shape (non-object
   entries are problems, never AttributeErrors), digest recomputation, and
   stray unpinned file detection. The decision-packets lane keeps its own
   equivalent inline validation — left unchanged to avoid regression risk.
10. absence is missing/not_established, never zero.

## Unified manifest integration — yes, recommended and done

The lane is registered in `scripts/recheck_manifest.json` as a required lane. It is
compatible because it shares the decision-packets bundle's pin file and schema —
the unified runner forbids duplicate scripts, not shared evidence roots. Verified:
unified runner reports 10/10 required lanes verified with zero registration problems.
The alternative (standalone lane outside the manifest) was rejected: the manifest's
stale-registration fail-closed check exists precisely to prevent unregistered lanes.

## Bounded tolerances (documented per issue)

- The lane trusts the pinned open-status vocabulary (`needs_review`/`unformalized`)
  as consumer-side constants — matching the producer's documented statuses. A
  producer-side vocabulary migration would surface as coverage mismatch, failing
  closed in the safe direction.
- Unknown keys in packets/edges are tolerated (never read as decision evidence);
  approval-shaped keys inside them are still caught by the recursive scan.

## Negative tests (32 in tests/test_recheck_pack_decision_edges.py)

omitted edge, closed-row edge, stale edge after status flip, digest mismatch,
approval-shaped role, weakened negation list, stronger edge class, decision-shaped
packet content with consistent digest (the key laundering case), nested decision key,
flipped packet state, circular packet-to-pack reference, malformed pack/requirements/
packet JSON, missing packet file, missing pack.json, duplicate edge ids, reordered
canonical alternatives, copied-lane requirement-status laundering, no-traceback structural tests,
alternatives non-dict/extra with consistent digest, wrong/missing/traversal edge
path, pin string-entry crash reproduction, wrong pin schema, stray unpinned file. Positive controls: vendored evidence verifies clean, exact-once
counts verified.
