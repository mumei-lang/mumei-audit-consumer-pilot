# Adoption noise modeling — scoping design input

Date: 2026-12-05
Status: docs-first design input only; implementation prohibited

## Boundary

This document classifies noise observed in T7 third/fourth/fifth executions and scopes a future quantitative exit measurement. It does not implement machinery and does not claim correctness, adequacy, approval, productivity, detection, resolution, separation, semantic equivalence, defect absence, lane reliability, or outcome quality.

## Observed noise taxonomy from T7 executions

| class | observed instances | current handling | measurement meaning |
|---|---|---|---|
| artifact freshness noise | fourth C5: periodic artifact predated execution; fifth C5: fresh run after execution start | fourth scored not-established; fifth established only after fresh completed run and validator verification | temporal admissibility of evidence, not lane correctness |
| trigger/transmission noise | fifth workflow_dispatch permission failure; reviewed nonce fallback in #224 | recorded as friction; fallback merge triggered fresh run | process path friction, never evidence that periodic verification itself is correct |
| ordering/procedure noise | fifth trigger occurred before gate reading rather than immediately after it; pre-registration prose finalization timestamp was imprecise by 10 seconds while commit ordering was valid | disclosed in analysis; commit object treated as authoritative ordering evidence | procedural deviation affecting interpretability; not automatically outcome-invalidating |
| reviewer-time capture noise | fifth some reviewer-time events appended after underlying steps; fourth no backfill reported; third closeout measurable for first time | explicit `reviewer_time_logging_backfilled` friction in fifth | precision limitation of duration/ordering capture |
| preexisting-state noise | fourth/fifth adoption already existed and was not reset | recorded as `preexisting_adoption_state` friction | weakens freshness of adoption act while preserving honest process evidence |
| actor-partition noise | third C2 not-established; fourth/fifth C2 not-measurable | reclassified after noise-gate tightening | measurement-design boundary rather than execution noise |
| governance provenance noise | historical suppression rationale unavailable | explicitly unreconstructed friction | missing provenance, not evidence for or against suppression correctness |
| schema/vocabulary noise | `not_established`/`not-established` spelling split across artifacts/docs | carried verbatim | comparability hazard for quantitative series |

## Proposed noise-model objects

A future quantitative model should separate four layers:

1. **Admissibility noise** — whether evidence may enter scoring at all: freshness, exact run identity, digest/byte closure, ordering prerequisites, actor partition.
2. **Capture noise** — whether occurrence-time recording is faithful: backfill, missing artifact references, sequence gaps, manual reconstruction.
3. **Environment/transmission noise** — permission failure, workflow trigger latency, executor/z3 runtime pinning, host drift, artifact expiration.
4. **Classification noise** — vocabulary drift, hyphen/underscore variants, boundary terms being reused across measurement families.

These layers must not be collapsed into one scalar "noise" score. A low-friction execution is not thereby correct or high quality.

## Quantitative exit-measurement input

Candidate measurable quantities, all process metrics only:

| metric | denominator | exit-use candidate |
|---|---|---|
| fresh-artifact admissibility rate | scored criteria with declared freshness requirement | whether freshness machinery is routinely satisfiable |
| trigger fallback incidence | execution attempts requiring periodic trigger | operational friction frequency, not reliability proof |
| occurrence-time capture defect incidence | reviewer-time sections/events | whether backfill/manual reconstruction is declining |
| ordering deviation incidence | pre-registered ordered steps | whether execution follows registered sequencing |
| vocabulary normalization incidence | emitted status tokens | whether series machinery can compare outcomes mechanically |
| missing provenance incidence | governed suppressions/decisions | whether governance rationale becomes reconstructible |

Recommended pre-registered exit rule shape: report each metric with exact numerator/denominator and confidence interval only where repeated executions form a meaningful cohort; never aggregate across unlike criteria without a fixed weighting rule. `not-measurable` must remain outside success/failure denominators.

## Design choice

Recommended first quantitative slice: a longitudinal process-quality dashboard over repeated T7 executions using the six metrics above, with no pass/fail threshold until at least several comparable executions exist. Thresholds set now would be arbitrary because there are only third/fourth/fifth observations and their measurement machinery changed between rounds.

## Non-goals

Do not infer adoption success, semantic correctness, reviewer productivity, lane reliability, model quality, defect absence, or outcome quality from noise reduction. Noise reduction only improves evidence interpretability.
