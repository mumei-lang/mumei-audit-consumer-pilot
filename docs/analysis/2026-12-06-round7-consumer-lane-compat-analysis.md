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

## Stage-3 and stage-5 follow-up — 2026-12-06

Stage-3 had three independent structural gaps, all addressed under the same exact-digest compatibility profile:

1. baseline bytes resolution did not recognize the exact content-addressed round-7 binding form;
2. reconstructed reports omitted the additive top-level `lane` field;
3. the round-7 profile did not yet inherit round-6's required verbatim `artifact_reason` transcription, and the reconstructed measurement-manifest access log missed the content-addressed baseline entry because of gap 1.

The expected access-log cardinality remains structural: three global entries plus four entries per measured row. The inspected round-7 manifests carry 119 entries for protection (3 + 4×29) and 243 for naturalistic (3 + 4×60), consistent with that reconstruction shape.

Stage-5 inspection found a related composed-report shape change rather than a row-schema change: the round-7 report is a unified two-lane document with `### protection lane` and `### naturalistic lane` sections plus lane-specific witness-retention bullets. Stage-5 therefore scopes distribution/refusal parsing to the exact lane section when the bundle plan digest is one of the two pinned round-7 digests, while legacy single-lane reports keep the prior whole-document parsing path. A single generic `*-measurement-report-source.json` pin is accepted only when unambiguous.

These adaptations remain structural replay compatibility only. They do not validate outcome correctness, lane reliability, semantic equivalence, copy intent, adequacy, approval, or outcome quality.
