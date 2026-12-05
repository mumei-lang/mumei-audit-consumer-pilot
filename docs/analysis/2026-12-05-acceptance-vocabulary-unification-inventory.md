# Acceptance vocabulary unification inventory

Date: 2026-12-05
Status: docs-first inventory and mapping design only; implementation prohibited

## Boundary

This document inventories status vocabulary and structures unification choices. It does not rename existing evidence, rewrite historical records, implement validators, or claim correctness, adequacy, approval, detection, resolution, separation, semantic equivalence, lane reliability, productivity, or outcome quality.

## Consumer-pilot inventory

Observed vocabulary families in consumer-pilot validators, evidence, and analysis documents:

| token | family | typical meaning here | notes |
|---|---|---|---|
| `verified` | structural validation | artifact structure/recomputation checks passed | never semantic correctness |
| `not_established` | structural validation or criterion score | fail-closed absence/insufficiency of evidence | dominant spelling in machine validators |
| `not-established` | human-facing criterion score | same conceptual class as `not_established` | hyphenated spelling appears in T7 analysis/reporting |
| `established` | noise gate/criterion score | process evidence sufficient under a pre-registered rule | does not imply approval or correctness |
| `not-measurable` | criterion score | structural actor/measurement partition absent | measurement-design boundary, not failure |
| `not_measurable` | legacy spelling variant | same conceptual class as `not-measurable` | rare spelling drift |
| `missing_evidence` | iteration evidence replay | required artifact/evidence absent | distinct from a present artifact that fails validation |
| `completed` | process execution | a script or capture path reached completion | not an acceptance judgment |
| `invalid` | input validation | malformed input/shape | usually local validation failure, not series outcome |
| `partial` | compatibility/reconstruction | additive partial diagnostic exists | must not be promoted to original exact replay |
| `complete` / `incomplete` | closure/coverage | coverage or closure accounting state | distinct from correctness |
| `aligned` / `diverged` | specification alignment | compatibility-spec comparison result | not correctness or semantic equivalence |
| `success` / `failed` | executor/tool output | producer/executor status vocabulary | should remain evidence payload, not be confused with consumer acceptance |

Immediate drift hazard: machine consumers cannot treat `not_established` and `not-established` or `not_measurable` and `not-measurable` as interchangeable without an explicit normalization rule. Historical records should remain verbatim.

## mumei-demo scenario vocabulary

mumei-demo uses scenario status vocabulary with different semantics:

| token | scenario meaning |
|---|---|
| `PASS` | scenario step passed its expected condition |
| `REJECTED` | expected failure failed correctly; this is a pass condition, not a bug |
| `CERTIFIED` | certification-bearing scenario state |
| `SKIPPED` | scenario/step not executed under declared conditions |
| `FAIL` | scenario expectation failed |

These are orchestration/scenario outcomes, not the same measurement dimension as consumer-pilot structural validation or T7 criteria.

## Mapping table candidate

| consumer-pilot token | closest mumei-demo operational analogue | safe mapping? | reason |
|---|---|---|---|
| `verified` | `PASS` | conditional | only when the compared check is the same structural/scenario check; never semantic equivalence |
| `not_established` / `not-established` | `FAIL` or absent evidence | not safe as-is | consumer token means evidence insufficient, not necessarily expectation failure |
| `established` | `PASS` | conditional | process criterion satisfied, not scenario pass |
| `not-measurable` / `not_measurable` | `SKIPPED` | partial | both exclude measurement, but not-measurable is a structural absence rather than a skip decision |
| `missing_evidence` | `SKIPPED` or `FAIL` | not safe as-is | depends on whether evidence was mandatory |
| `REJECTED` analogue | none | no direct mapping | expected-failure semantics do not exist in consumer vocabulary |
| `CERTIFIED` analogue | none | no direct mapping | consumer validators do not establish certification |

## Unification options

| option | design | advantages | costs/risks |
|---|---|---|---|
| A. unify into one cross-repo vocabulary | choose one closed enum for all future artifacts | simple mechanical joins | high migration cost; historical meaning not preserved; collision between structural validation and scenario semantics |
| B. keep vocabularies, add versioned mapping profile | preserve producer/consumer/scenario tokens and define explicit many-to-one comparison dimensions | lowest rewrite risk; honest about non-equivalence | joins require profile version; mapping may be mistaken for semantic equality |
| C. normalize only spelling variants inside consumer-pilot | canonicalize future consumer machine tokens, keep historical verbatim | removes known drift without cross-repo semantic compression | does not solve mumei-demo mapping |
| D. do nothing | document-only inventory | no migration risk | repeated manual interpretation and join errors |

Recommended: **B plus C**. Use a versioned mapping profile for cross-repo comparison dimensions, and separately canonicalize future consumer-pilot machine spellings. Do not rewrite historical evidence. Any mapping table must carry a boundary that it is an operational comparison aid, not a claim that the mapped statuses have identical semantics.

## Required future schema decisions

- exact token spelling per artifact family;
- whether hyphenated human-facing tokens are prohibited in machine-readable outputs;
- mapping profile schema/version and digest-pinning rule;
- explicit `not_applicable`/`not_measured` distinction;
- fail-closed behavior for unmapped tokens;
- historical verbatim preservation and compatibility-profile mechanism.

## Non-goals

Do not use vocabulary alignment as evidence of correctness, adequacy, approval, semantic equivalence, defect absence, operational success, productivity, or outcome quality.
