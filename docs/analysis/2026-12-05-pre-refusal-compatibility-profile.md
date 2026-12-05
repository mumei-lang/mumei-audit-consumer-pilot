# Pre-refusal compatibility profile for iteration-2 stage-1 replay

Date: 2026-12-05
Status: implemented in stage-1 replay

## Decision

Stage-1 replay now selects an explicit aggregation-compatibility profile from the frozen evaluation-plan digest rather than rewriting historical round-1 evidence or silently accepting either schema.

| profile | binding | rule |
|---|---|---|
| `iteration2-pre-refusal/v0` | exactly round-1 frozen plan digest `7c8a3961eb3a4748761b8cab75a136bb0a93a5a8a9251c2596e8385d26715e27` | `aggregation.generation_refused` must be absent; refusal-aware plan keys are forbidden |
| `iteration2-refusal-aware/v1` | default for every other frozen plan digest | `aggregation.generation_refused` must exactly equal the sorted frozen refused-row intersection for each cohort |

This is deliberately not an auto-detection rule based only on missing keys. An unknown future bundle cannot silently fall back to the historical pre-refusal interpretation by omitting refusal fields.

## Round results

With the profile implemented:

- round 1: stage-1 replay `verified`, 26/26 rows matched, profile `iteration2-pre-refusal/v0`
- round 2: stage-1 replay `verified`, 20/20 rows matched, profile `iteration2-refusal-aware/v1`
- round 3: stage-1 replay `verified`, 26/26 rows matched, profile `iteration2-refusal-aware/v1`

The persisted round-1 and round-2 stage-1 consumer results are stored beside the round bundles. They contain redacted row outcomes and do not expose classification values.

## Negative coverage

Tests cover both directions of schema confusion:

- adding `aggregation.generation_refused` to a pinned pre-refusal round-1 report is rejected;
- omitting `aggregation.generation_refused` from a refusal-aware round-3 report is rejected.

## Boundary

This compatibility profile concerns only mechanical historical-schema interpretation of the measured-row aggregation fields. It is not evidence of correctness, adequacy, approval, detection, resolution, separation, semantic equivalence, or semantic validity of the historical measurement design.
