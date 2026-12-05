# Round-7 split-lane consumer precheck

Date: 2026-12-05
Status: docs-first consumer-side precheck only; no round-7 implementation, generation, measurement, or outcome use

## Boundary

This document prechecks consumer validator impact if round-7 uses unified split lanes: a production/protection lane with copy prohibition and a separate measurement lane without prohibition. It does not execute round-7, inspect private outcomes, implement validators, or claim correctness, adequacy, approval, generation quality, semantic equivalence, copy intent, defect absence, resolution truth, productivity, or outcome quality.

## Input design constraint

The round-7 design input recommends split lanes when both operational protection and natural-tendency measurement matter. The central consumer requirement is strict non-pooling: a protection-lane copy metric is instruction-compliance evidence, while a measurement-lane copy metric may be natural-tendency evidence only if its guidance and blinding conditions are pre-registered accordingly.

## Lane identity metadata requirements

A consumer-compatible round-7 artifact family needs explicit, machine-checkable lane identity on every row-bearing artifact:

| artifact family | minimum lane metadata | fail-closed rule |
|---|---|---|
| frozen plan | `lane_id`, lane-local row id, guidance digest, measurement-label (`instruction_compliance`/`instruction_affected`/`natural_tendency`/`not_declared`) | missing/unknown lane or label rejects the plan profile |
| generation manifest | row key containing or joinable to exactly one lane, refusal/adoption state, model/decode/policy digests | ambiguous cross-lane row identity rejects manifest |
| refusals | same lane-qualified row key as manifest | unqualified or duplicated lane rows fail coverage |
| candidate bundle/sidecar | lane-qualified artifact references and sidecar coverage keys | missing lane or unresolved reference fails closure |
| measurement report | lane-separated sections/tables, lane-local numerator/denominator, exact measurement-label prose | pooled or unlabeled metric fails consistency validation |
| freeze handoff | immutable mapping from lane id to guidance/policy/machinery revisions | post-freeze lane metadata mutation is a compatibility break |

Recommended closed lane vocabulary for round-7: `protection` and `measurement`. Additional lanes must use a new profile version rather than silent extension.

## Non-pooling validation requirements

Consumer validators should fail closed when any of the following are present:

1. a numerator/denominator aggregates protection and measurement rows without a pre-registered pooled estimand;
2. a table compares lane outcomes as if they were the same measurement construct;
3. row keys collide across lanes and the artifact does not preserve lane identity;
4. exact coverage is reported only globally while lane-local adopted/refused coverage is incomplete;
5. semantic-copy tier distributions omit the measurement label;
6. refusal outcomes are retried, imputed, or reassigned across lanes;
7. a lane is described as natural-tendency while its guidance contains copy-prohibition or tier-evasion instructions.

A pooled secondary analysis may exist only if pre-registered as a separate estimand. It must not replace lane-local primary endpoints.

## Consumer machinery impact inventory

| area | expected impact | required adaptation before round-7 consumer validation |
|---|---|---|
| compatibility registry | high | add a new producer revision/profile only after freeze; v0 profiles must continue to reject lane-shaped artifacts rather than silently parse them |
| row identity parsing | high | extend row keys or join keys with lane identity; reject collisions |
| exact coverage accounting | high | compute adopted/refused disjoint coverage per lane and then optionally report a derived overall count labeled as aggregate accounting only |
| sidecar/replay closure | high | sidecar coverage keys must include lane identity or an unambiguous lane-qualified artifact reference |
| semantic-copy validator | medium/high | input rows must carry lane id and measurement label; M4/M5-style outputs must not be pooled across constructs |
| stage validators | medium | stage-1/2/3 validators need a versioned profile for lane-shaped reports and evidence rows |
| composed-report consistency | medium/high | table/prose consistency rules must understand lane sections and reject absent lane labels |
| regression fixtures | low/medium | historical round fixtures remain unchanged; add synthetic split-lane fixtures before using real round-7 evidence |
| vocabulary mapping | medium | lane statuses may reuse existing tokens, but measurement labels are dimensions, not new acceptance verdicts |

## Required synthetic fixtures before real evidence

Before consuming round-7 outcomes, add synthetic fixtures covering at least:

- complete two-lane closure with disjoint adopted/refused rows;
- missing lane id;
- unknown lane id;
- row-id collision across lanes without lane qualification;
- missing measurement label;
- protection row incorrectly labeled natural-tendency;
- pooled denominator with no pre-registered pooled estimand;
- lane-local coverage complete but global prose overstating equivalence;
- refusal in one lane and adoption in the other with no cross-lane substitution;
- sidecar missing exactly one measurement-lane row;
- extra third lane rejected as outside the closed profile.

## Recommended consumer adaptation sequence

1. freeze lane vocabulary and artifact identity schema with the producer pre-registration;
2. implement synthetic split-lane fixtures and fail-closed validation before real evidence arrives;
3. version the compatibility profile rather than mutating round-6 behavior;
4. validate lane-local exact coverage first, then stage replay, then composed-report consistency;
5. keep all historical regression fixtures unchanged.

## Conclusion

Round-7 split lanes are not consumer-compatible with current evidence shape by default. The blocking requirement is not row count but lane identity and non-pooling discipline. Consumer readiness requires a versioned artifact profile and synthetic fail-closed fixtures before any real round-7 evidence is interpreted.

## Non-goals

Do not use lane separation, agreement, disagreement, or copy-tier distributions as evidence of correctness, adequacy, approval, copy intent, semantic equivalence, defect absence, productivity, or outcome quality.
