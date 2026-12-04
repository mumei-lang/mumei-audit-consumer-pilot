# Pack/decision-edge lane semantic export — consumer-pilot#106

Follow-up to semantic-export-coverage-expansion (#104/#105).

## Coverage movement (live vendored evidence)

| lane | before | after | justification |
|---|---|---|---|
| lane:easter3-pack | not_established | established | per-check results are genuine consumer recomputation: artifact digests re-hashed byte-exactly, host observations recomputed against pinned outputs, matrix structure revalidated |
| lane:payment-ledger-pack | not_established | established | same shape — digest recomputation plus independent host arithmetic checks |
| lane:ymd2ord-pack | not_established | established | same shape; verification/mutation reruns depend on the explicitly supplied trusted mumei binary and stay labeled as such (never independent solver evidence) |
| lane:pack-decision-edges | not_established | established | pin digest verification is byte identity; edge classification and packet content validation are finite structural observations; human decision and approval remain gaps |

## Honestly uncovered — with concrete reasons

`lane:multi-round-measurement` and `lane:replacement-measurement` remain
`not_established`: their cross-checks recount aggregate series and terminal
states, but the recomputation is series-level rather than per-artifact-edge,
so no honest edge-level export exists today. Documenting this instead of
inventing coverage — a series recount is not an edge.

## Mapping discipline

`export_from_checks` maps each lane check by the class the lane itself
already established: content_identity checks become digest-layer edges
(byte identity, boolean established); finite observations, assumed
correspondences and producer-declared surfaces become semantic-layer
presence edges, never truth. Unknown classes never enter the export;
colon-carrying or malformed names are dropped (the merge-side floor also
rejects them). Never-established vocabulary surfaces as explicit gaps.
