# Round-7 consumer lane compatibility analysis — 2026-12-06

## Scope

Consumer-side schema compatibility for the round-7 unified split-lanes evidence shape. This analysis is structural only: it establishes whether reported consumer divergence is additive key/schema evolution or a substantive byte/pin inconsistency. It is never correctness, adequacy, approval, outcome-quality, semantic-equivalence, copy-intent, detection, or lane-reliability evidence.

## Verified structural facts

The round-7 evidence-permanence branch `mumei-lang/mumei-demo` `origin/devin/round7-report` contains lane-separated plan/report/policy artifacts. Consumer recomputation of the canonical plan digests matches the embedded pins exactly:

| lane | recomputed plan sha256 |
|---|---|
| protection | `9607b3150b03a51f6f06fa3ab3a626416bd1f4a7fe7c8fae27be250a9f4a4de3` |
| naturalistic | `0aab739a8e56f20e65fb3f0c0bbc36a2f1f8d6449ea633126d9fd21ec7db7965` |

Additive changes relative to rounds 1-6 are:

1. top-level plan `lane`, closed to `protection` or `naturalistic`;
2. top-level measurement-report `lane` bound to the same lane as its evaluation-plan digest;
3. generation policy `guidance_variant`, closed to the same lane vocabulary;
4. baseline binding reference form `round7-freeze-input-sha256:<digest>`, where the suffix exactly equals the binding `sha256` in the inspected plans.

## Projection and candidate-pin divergence analysis

The observed `report_projection_missing` and report candidate-pin mismatch counts are not evidence of a substantive row-level inconsistency. The row `cohort_key` shape remains `{"id", "run"}` and row `candidate_artifact` remains `{"reference", "sha256"}`. The immediate structural cause is the additive top-level report `lane` key: legacy exact-key validation rejected each report shape, the generation consumer then excluded those reports from its validated-report projection, and downstream row comparisons cascaded into missing rows and pin mismatches.

Independent structural comparison on the evidence-permanence branch shows exact manifest/report row coverage and exact candidate-pin agreement:

| lane | manifest entries | report rows | missing report rows | candidate-pin mismatches |
|---|---:|---:|---:|---:|
| protection | 29 | 29 | 0 | 0 |
| naturalistic | 60 | 60 | 0 | 0 |

This comparison is byte-structure agreement only. It does not establish measurement correctness, semantic equivalence, outcome quality, or approval.

## Consumer compatibility decision

Round-7 lane-aware parsing is enabled only for the two exact pinned plan digests above and the round-7 producer compatibility revision `8506340747822414d769f673e276b5d3449a12dc`. Rounds 1-6 retain legacy exact-key behavior. The content-addressed round-7 baseline reference is accepted in stage-0 only when the reference suffix exactly equals the pinned binding digest; byte recomputation remains mandatory.

## Remaining boundary

This change does not execute round-7 consumer verification and does not validate lane-contrast endpoint correctness. Full verification still requires the complete lane bundles and replay sidecars.
