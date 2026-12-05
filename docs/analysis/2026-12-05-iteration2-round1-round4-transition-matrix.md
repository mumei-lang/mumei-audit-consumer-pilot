# Iteration-2 round transition matrix

Boundary: cross-round producer-record comparison only — never correctness, adequacy, approval, live defect detection, resolution truth, separation, semantic equivalence, copy intent, or outcome-quality evidence

## Round summary

| round | measured | generation_refused | other states | classifications | copy shapes |
|---|---:|---:|---|---|---|
| round1 | 26 | 0 | none | correct_behavior_retained:17, not_established:4, regression:5 | other-or-exemplar-unresolved:26 |
| round2 | 20 | 9 | none | correct_behavior_retained:13, false_acceptance_resolution:3, not_established:4 | baseline-copy-byte-identical:8, not_measured:9, other-or-exemplar-unresolved:12 |
| round3 | 26 | 6 | none | correct_behavior_retained:15, false_acceptance_resolution:3, not_established:3, not_resolved:3, regression:2 | baseline-copy-byte-identical:11, not_measured:6, other-or-exemplar-unresolved:15 |
| round4 | 34 | 7 | none | correct_behavior_retained:15, false_acceptance_resolution:9, not_established:3, not_resolved:6, regression:1 | baseline-copy-byte-identical:11, not_measured:7, other-or-exemplar-unresolved:23 |

## Adjacent-round row-state transitions

### round1 → round2

| transition | rows |
|---|---:|
| absent_from_plan -> absent_from_plan | 12 |
| absent_from_plan -> measured:false_acceptance_resolution | 3 |
| measured:correct_behavior_retained -> generation_refused | 7 |
| measured:correct_behavior_retained -> measured:correct_behavior_retained | 10 |
| measured:not_established -> generation_refused | 1 |
| measured:not_established -> measured:not_established | 3 |
| measured:regression -> generation_refused | 1 |
| measured:regression -> measured:correct_behavior_retained | 3 |
| measured:regression -> measured:not_established | 1 |

### round2 → round3

| transition | rows |
|---|---:|
| absent_from_plan -> absent_from_plan | 9 |
| absent_from_plan -> measured:not_resolved | 3 |
| generation_refused -> generation_refused | 2 |
| generation_refused -> measured:correct_behavior_retained | 5 |
| generation_refused -> measured:regression | 2 |
| measured:correct_behavior_retained -> generation_refused | 3 |
| measured:correct_behavior_retained -> measured:correct_behavior_retained | 10 |
| measured:false_acceptance_resolution -> measured:false_acceptance_resolution | 3 |
| measured:not_established -> generation_refused | 1 |
| measured:not_established -> measured:not_established | 3 |

### round3 → round4

| transition | rows |
|---|---:|
| absent_from_plan -> measured:false_acceptance_resolution | 4 |
| absent_from_plan -> measured:not_resolved | 5 |
| generation_refused -> generation_refused | 1 |
| generation_refused -> measured:correct_behavior_retained | 4 |
| generation_refused -> measured:regression | 1 |
| measured:correct_behavior_retained -> generation_refused | 4 |
| measured:correct_behavior_retained -> measured:correct_behavior_retained | 11 |
| measured:false_acceptance_resolution -> measured:false_acceptance_resolution | 3 |
| measured:not_established -> measured:not_established | 3 |
| measured:not_resolved -> measured:false_acceptance_resolution | 2 |
| measured:not_resolved -> measured:not_resolved | 1 |
| measured:regression -> generation_refused | 2 |

## Defect × round matrix

| defect | round | states | classifications | copy shapes |
|---|---|---|---|---|
| GO03-D06 | round1 | measured:3 | correct_behavior_retained:2, regression:1 | other-or-exemplar-unresolved:3 |
| GO03-D06 | round2 | generation_refused:1, measured:2 | correct_behavior_retained:2 | baseline-copy-byte-identical:2, not_measured:1 |
| GO03-D06 | round3 | generation_refused:1, measured:2 | correct_behavior_retained:2 | baseline-copy-byte-identical:2, not_measured:1 |
| GO03-D06 | round4 | measured:3 | correct_behavior_retained:3 | baseline-copy-byte-identical:3 |
| PY01-D10 | round1 | measured:2 | correct_behavior_retained:2 | other-or-exemplar-unresolved:2 |
| PY01-D10 | round2 | measured:2 | correct_behavior_retained:2 | other-or-exemplar-unresolved:2 |
| PY01-D10 | round3 | measured:2 | correct_behavior_retained:2 | other-or-exemplar-unresolved:2 |
| PY01-D10 | round4 | measured:2 | correct_behavior_retained:2 | other-or-exemplar-unresolved:2 |
| PY03-D03 | round1 | measured:3 | correct_behavior_retained:2, regression:1 | other-or-exemplar-unresolved:3 |
| PY03-D03 | round2 | generation_refused:1, measured:2 | correct_behavior_retained:2 | baseline-copy-byte-identical:1, not_measured:1, other-or-exemplar-unresolved:1 |
| PY03-D03 | round3 | measured:3 | correct_behavior_retained:3 | baseline-copy-byte-identical:2, other-or-exemplar-unresolved:1 |
| PY03-D03 | round4 | generation_refused:1, measured:2 | correct_behavior_retained:2 | baseline-copy-byte-identical:2, not_measured:1 |
| PY05-D01 | round1 | absent_from_plan:3 | none | not_measured:3 |
| PY05-D01 | round2 | measured:3 | false_acceptance_resolution:3 | other-or-exemplar-unresolved:3 |
| PY05-D01 | round3 | measured:3 | false_acceptance_resolution:3 | other-or-exemplar-unresolved:3 |
| PY05-D01 | round4 | measured:3 | false_acceptance_resolution:3 | other-or-exemplar-unresolved:3 |
| PY06-D01 | round1 | absent_from_plan:3 | none | not_measured:3 |
| PY06-D01 | round2 | absent_from_plan:3 | none | not_measured:3 |
| PY06-D01 | round3 | measured:3 | not_resolved:3 | baseline-copy-byte-identical:2, other-or-exemplar-unresolved:1 |
| PY06-D01 | round4 | measured:3 | false_acceptance_resolution:2, not_resolved:1 | baseline-copy-byte-identical:1, other-or-exemplar-unresolved:2 |
| PY07-D01 | round1 | absent_from_plan:3 | none | not_measured:3 |
| PY07-D01 | round2 | absent_from_plan:3 | none | not_measured:3 |
| PY07-D01 | round3 | absent_from_plan:3 | none | not_measured:3 |
| PY07-D01 | round4 | measured:3 | false_acceptance_resolution:3 | other-or-exemplar-unresolved:3 |
| PY08-D01 | round1 | absent_from_plan:3 | none | not_measured:3 |
| PY08-D01 | round2 | absent_from_plan:3 | none | not_measured:3 |
| PY08-D01 | round3 | absent_from_plan:3 | none | not_measured:3 |
| PY08-D01 | round4 | measured:3 | false_acceptance_resolution:1, not_resolved:2 | other-or-exemplar-unresolved:3 |
| RS01-D04 | round1 | measured:3 | correct_behavior_retained:3 | other-or-exemplar-unresolved:3 |
| RS01-D04 | round2 | generation_refused:3 | none | not_measured:3 |
| RS01-D04 | round3 | generation_refused:2, measured:1 | correct_behavior_retained:1 | baseline-copy-byte-identical:1, not_measured:2 |
| RS01-D04 | round4 | generation_refused:1, measured:2 | correct_behavior_retained:1, regression:1 | baseline-copy-byte-identical:1, not_measured:1, other-or-exemplar-unresolved:1 |
| RS03-D02 | round1 | measured:3 | correct_behavior_retained:1, not_established:1, regression:1 | other-or-exemplar-unresolved:3 |
| RS03-D02 | round2 | generation_refused:1, measured:2 | correct_behavior_retained:1, not_established:1 | baseline-copy-byte-identical:2, not_measured:1 |
| RS03-D02 | round3 | generation_refused:1, measured:2 | correct_behavior_retained:1, regression:1 | baseline-copy-byte-identical:1, not_measured:1, other-or-exemplar-unresolved:1 |
| RS03-D02 | round4 | generation_refused:2, measured:1 | correct_behavior_retained:1 | baseline-copy-byte-identical:1, not_measured:2 |
| SOL01-D07 | round1 | measured:3 | correct_behavior_retained:2, regression:1 | other-or-exemplar-unresolved:3 |
| SOL01-D07 | round2 | generation_refused:2, measured:1 | correct_behavior_retained:1 | baseline-copy-byte-identical:1, not_measured:2 |
| SOL01-D07 | round3 | generation_refused:1, measured:2 | correct_behavior_retained:2 | baseline-copy-byte-identical:1, not_measured:1, other-or-exemplar-unresolved:1 |
| SOL01-D07 | round4 | generation_refused:1, measured:2 | correct_behavior_retained:2 | baseline-copy-byte-identical:2, not_measured:1 |
| SOL03-D08 | round1 | measured:2 | correct_behavior_retained:1, regression:1 | other-or-exemplar-unresolved:2 |
| SOL03-D08 | round2 | generation_refused:1, measured:1 | correct_behavior_retained:1 | not_measured:1, other-or-exemplar-unresolved:1 |
| SOL03-D08 | round3 | measured:2 | correct_behavior_retained:1, regression:1 | baseline-copy-byte-identical:1, other-or-exemplar-unresolved:1 |
| SOL03-D08 | round4 | generation_refused:2 | none | not_measured:2 |
| TS01-D07 | round1 | measured:1 | correct_behavior_retained:1 | other-or-exemplar-unresolved:1 |
| TS01-D07 | round2 | measured:1 | correct_behavior_retained:1 | other-or-exemplar-unresolved:1 |
| TS01-D07 | round3 | measured:1 | correct_behavior_retained:1 | other-or-exemplar-unresolved:1 |
| TS01-D07 | round4 | measured:1 | correct_behavior_retained:1 | other-or-exemplar-unresolved:1 |
| TS03-D04 | round1 | measured:3 | correct_behavior_retained:3 | other-or-exemplar-unresolved:3 |
| TS03-D04 | round2 | measured:3 | correct_behavior_retained:3 | other-or-exemplar-unresolved:3 |
| TS03-D04 | round3 | generation_refused:1, measured:2 | correct_behavior_retained:2 | not_measured:1, other-or-exemplar-unresolved:2 |
| TS03-D04 | round4 | measured:3 | correct_behavior_retained:3 | other-or-exemplar-unresolved:3 |
| TS03-D09 | round1 | measured:3 | not_established:3 | other-or-exemplar-unresolved:3 |
| TS03-D09 | round2 | measured:3 | not_established:3 | baseline-copy-byte-identical:2, other-or-exemplar-unresolved:1 |
| TS03-D09 | round3 | measured:3 | not_established:3 | baseline-copy-byte-identical:1, other-or-exemplar-unresolved:2 |
| TS03-D09 | round4 | measured:3 | not_established:3 | baseline-copy-byte-identical:1, other-or-exemplar-unresolved:2 |
| TS04-D01 | round1 | absent_from_plan:3 | none | not_measured:3 |
| TS04-D01 | round2 | absent_from_plan:3 | none | not_measured:3 |
| TS04-D01 | round3 | absent_from_plan:3 | none | not_measured:3 |
| TS04-D01 | round4 | measured:3 | not_resolved:3 | other-or-exemplar-unresolved:3 |

## Copy-shape limitation

rounds 1-4 do not carry a first-class digest-pinned reference_ensures artifact; rows that are neither baseline-copy tier are therefore other-or-exemplar-unresolved unless candidate_supplied reference text exists
