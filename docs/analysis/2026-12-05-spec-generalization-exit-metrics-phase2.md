# Spec discovery generalization phase 2 — exit metrics design

Date: 2026-12-05
Status: docs-first metric narrowing only; implementation prohibited

## Boundary

This document narrows quantitative exit-measurement candidates from the specification refinement generalization scoping. It uses structural lessons from measurement-series rounds 1-7 designs, but does not execute measurement or claim correctness, adequacy, approval, generation quality, semantic equivalence, copy intent, defect absence, resolution truth, productivity, or outcome quality.

## Narrowing principle

A domain-general exit metric must measure evidence integrity or measurement power, not outcome desirability. Metrics that reward adoption, resolution, low refusal, or low copy rates are domain-specific outcome metrics and must not become general exit gates.

## Candidate metrics from rounds 1-7 structure

| metric | rounds 1-7 structural basis | domain-general? | exit-use recommendation |
|---|---|---|---|
| exact coverage integrity | adopted/refused disjointly cover frozen rows | yes | primary gate candidate |
| measured-row yield | measured rows / frozen rows by cohort/lane | yes, as power evidence | primary reporting metric, not pass/fail quality gate |
| refusal incidence | first-class refusal accounting | yes | reporting/power-design input, never minimize as a goal |
| negative-control retention | TS04-D01-style unresolved negative controls | mostly yes, if domain can construct controls | primary gate candidate where controls exist |
| mutation/vacuity diagnostic coverage | specimen and contract weakening controls | partially; requires domain semantics | adapter-specific secondary metric |
| reproducible replay closure | sidecar/executor/z3/artifact digest replay | yes | primary gate candidate |
| evidence freshness/provenance closure | execution-time artifacts and digest pinning | yes | primary gate candidate |
| lane/construct integrity | round-7 non-pooling and measurement-label discipline | yes whenever multiple constructs exist | conditional primary gate |
| resolution rate | verification outcome distribution | no as a general exit gate | domain-specific outcome metric only |
| copy-tier rate | semantic-copy measurement | no as a general exit gate | domain-specific behavioral metric only |
| noise/friction incidence | T7 process captures | yes as process-quality evidence | longitudinal reporting, threshold deferred |

## Recommended exit metric core

Recommended core set for a generalized spec-discovery pilot:

1. **exact coverage integrity** — planned rows are exhaustively and disjointly accounted as adopted/measured/refused/excluded under pre-registered rules;
2. **independent replay closure** — digest-pinned artifacts can be structurally replayed or explicitly fail closed with exact missing keys;
3. **negative-control integrity** — pre-registered controls behave as alarms, with no imputation or suppression;
4. **measurement-power adequacy** — each cohort/lane reports exact measured denominators and whether its pre-registered power target was met; zero-power cohorts remain zero-power rather than negative evidence;
5. **construct separation integrity** — instruction-compliance, instruction-affected, naturalistic, protection, measurement, or other construct labels are complete and non-pooled unless a pooled estimand was pre-registered;
6. **provenance closure** — every transformation/suppression/refinement has digest-pinned actor/rule/reason evidence or an explicit `not_established` state.

These are evidence-process exit criteria. They do not certify specification adequacy.

## Suggested decision rule shape

Use a two-part rule:

- **integrity gate**: exact coverage, replay closure, control integrity, construct separation, and provenance closure must be `established` or the measurement cannot exit;
- **power report**: measured-row yield and confidence/power adequacy are reported per cohort/lane with exact denominators, but low outcome rates are not converted into failure or success by themselves.

Thresholds for power must be domain-specific and pre-registered from variance/assumed rates. Do not reuse round-specific numerical rates as universal thresholds.

## Round-7-specific caution

Round-7 lane contrast can inform how construct separation and power reporting work, but its copy/resolution/refusal outcomes must not be generalized as domain exit thresholds. The generalizable elements are the accounting structures: lane identity, non-pooling, exact coverage, refusal-as-outcome, negative-control alarms, digest-pinned replay, and pre-registered power reporting.

## Non-goals

Do not use these exit metrics to claim specification correctness, implementation correctness, business adequacy, semantic equivalence, defect absence, generation quality, approval, productivity, or outcome quality.
