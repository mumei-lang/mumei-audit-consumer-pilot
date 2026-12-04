# Semantic export coverage expansion — consumer-pilot#104

## What gained coverage

| lane | coverage | what the export honestly carries |
|---|---|---|
| lane:migration-trust-report (aggregate) | established | composition-only: coverage composed worst-child-wins from the three migration rows, no independent edges, never double-counted |
| lane:migration-readiness | established | content identity of chain digests/wholesale re-derivation/pack cross-pin; approval surface scan as finite observation; readiness verdict producer-declared |
| lane:payment-readiness | established | same shape, single-lane |
| lane:reqlinked-validation | established | artifact digest recomputation, pack pin, input digest bindings as content identity; structural scan + contemporaneity classification as finite observations; validation verdicts producer-declared |
| lane:refinement-candidates | established | artifact digest, pack pin, reference resolution as content identity; shape scan finite observation; generation status and candidate content producer-declared |
| lane:decision-packets | established | pinned-bytes and reference digest bindings as content identity; packet shape validation as finite observation; decision content producer-declared; human decision/approval as permanent gaps |

## What remains uncovered — honestly

`lane:easter3-pack`, `lane:payment-ledger-pack`, `lane:ymd2ord-pack`,
`lane:pack-decision-edges`, `lane:multi-round-measurement`,
`lane:replacement-measurement` stay `not_established`: these lanes verify
pin integrity and artifact shapes but do not yet expose edge-level
semantic structure per artifact. Coverage expansion is not a score —
inventing exports for them would inflate meaning, so they remain explicit.

## Honesty notes

- Multi-row lanes merge row exports with row-namespaced edge names
  (`row:edge`); merging never invents edges, drops no gaps.
- The aggregate composition never inflates: any invalid child makes the
  aggregate invalid; missing children leave it not_established.
- Producer-declared rows (readiness verdicts, validation verdicts,
  decision content) are never independently counted even though their
  carrier bytes pin byte-exactly.
