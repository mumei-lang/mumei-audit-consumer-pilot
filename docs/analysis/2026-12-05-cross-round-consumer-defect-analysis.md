# Cross-round consumer defect detection analysis

Date: 2026-12-05
Status: consumer-side analysis of evidence-chain defects only; not correctness, adequacy, approval, detection, resolution, separation, verifier-correctness, or semantic-equivalence evidence

## Scope

This note compares the defects rejected by independent consumer re-checking across iteration-2 rounds 1-3 and evaluates whether the round-3 defensive packaging validation covers the recurring classes. "Defect" here means a consumer-visible evidence-chain inconsistency or missing closure that caused fail-closed rejection or required resupply. It does not mean a semantic measurement defect.

## Round progression

| Round | Consumer outcome path | Defects detected | Evidentiary significance |
| --- | --- | ---: | --- |
| round-1 | first-pass verified in both lanes | 0 | Exercised only the conforming path. |
| round-2 | first bundle rejected, amended bundle verified | 2 | First real negative-path evidence: detection, producer correction, supersession, and re-acceptance. |
| round-3 | first bundle rejected, nested correction rejected, final bundle verified; first sidecar replaced, first v2 upload rejected, completed v2 accepted | 4 | Negative-path coverage extended from bundle content into packaging structure, replay closure, and transfer integrity. |

## Defect inventory and classes

| # | Round | Consumer-visible defect | Class | Consumer detection surface |
| ---: | --- | --- | --- | --- |
| 1 | round-2 | `PINNED_SOURCE.producer_reference` named `mumei-lang/mumei-demo` while referencing a commit outside that repository | provenance/reference coherence | producer revision compatibility and repository coherence check |
| 2 | round-2 | three evaluated training rows carried `witness_provenance_classification: null` | incomplete evidence field / classification completeness | strict row schema and byte-backed witness accounting |
| 3 | round-3 | first bundle omitted `generation_evidence.json` and generation workspace bytes | packaging omission | generation lane artifact resolution and row-chain coverage |
| 4 | round-3 | first corrected tarball nested a complete corrected tree inside the old tree instead of making it the root | packaging structure defect | file-count/layout inventory and official extraction-root lane re-check |
| 5 | round-3 | first replay sidecar lacked runtime shared-library closure, loader environment, executable-bit clarity, final-bundle binding, and exact argv order | replay input closure defect | manual exact-replay closure analysis and runtime-sensitive mismatch isolation |
| 6 | round-3 | first sidecar-v2 attachment was truncated: sha256 mismatch and gzip/tar EOF | transfer integrity defect | independent tarball sha256, byte-count, gzip, and tar validation |

Classes 3-6 are all packaging/transfer/runtime-supply failures rather than measurement-output contradictions. Four of the six total defects are therefore in the supply-chain surface around the evidence, not in the frozen plan or measured row semantics.

## Recurrence pattern

The recurring pattern is not careless validation alone; it is a boundary gap between production and transport:

1. producer machinery created or selected evidence bytes;
2. packaging/transfer assembled or moved those bytes through a different path;
3. the consumer received a artifact whose individual measurement bytes could be valid but whose enclosing bundle was incomplete, malformed, or inaccessible;
4. consumer byte validation detected the enclosure failure without needing to trust producer intent.

This is the same class boundary exploited by supply-chain failures generally: valid contents do not imply a valid package, and a valid package digest does not imply that the bytes supplied under that digest are complete.

## Coverage of the round-3 defensive validation

mumei-demo#662 adds defensive tarball validation for root inventory, no-nesting, generation evidence presence, and `PINNED_SOURCE` digest agreement. Consumer assessment of coverage:

| Defect class | Covered by #662-style validation? | Assessment |
| --- | --- | --- |
| generation evidence omission (#3) | yes | Required-file inventory catches the omission before upload. |
| nested tarball structure (#4) | yes | Root inventory/no-nesting validation catches the exact recurrence. |
| producer-reference coherence (#1) | partially | Packaging-time producer-reference validation existed in round-3 machinery, but #662 is not a complete revision-compatibility or repository-membership proof system. |
| witness-field completeness (#2) | partially | `PINNED_SOURCE` digest agreement cannot establish semantic field completeness; consumer lane validation remains necessary. |
| replay sidecar closure (#5) | no | Requires sidecar-specific runtime closure validation, not bundle tarball validation. |
| truncated transfer (#6) | no | Requires post-upload download/byte-count/sha256 reconciliation; validation before upload cannot detect transport truncation. |

#662 is therefore a necessary permanent control for bundle packaging structure, but not a sufficient control for the full defect surface. It closes the two clearest tarball construction recurrences while leaving transfer integrity and replay closure to separate gates.

## Recommended permanent gates

1. **Bundle packaging gate**: keep #662-style structural validation mandatory before any bundle upload.
2. **Transfer reconciliation gate**: after upload, download the stored object and compare sha256 and byte count before announcing it. Never hash a file while a background writer may still be appending.
3. **Sidecar closure gate**: validate executor/runtime bytes, loader environment, executable mode, argv order, target binding, supersession, port/witness coverage, and digest closure before upload.
4. **Consumer acceptance gate**: retain independent extraction-root validation even when producer validation passes. Consumer validation is the negative-path evidence source and must not become a wrapper around producer confidence.
5. **Supersession registry**: record superseded tarball digests and reasons so a final clean artifact does not erase the correction history.

## Conclusion

The three-round progression shows the consumer lane moving from a conforming-path checker in round-1 to an operational detection loop in rounds 2-3. The highest-frequency defect class is now packaging/transfer/runtime supply rather than schema semantics. #662 is appropriate as a permanent bundle-structure defense, but transfer reconciliation and sidecar closure validation are still required as separate producer-side gates, with consumer fail-closed re-checking retained as the independent acceptance boundary.
