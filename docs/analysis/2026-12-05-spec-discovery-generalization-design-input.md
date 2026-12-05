# Spec discovery / verification / refinement generalization — design input

Date: 2026-12-05
Status: docs-first scoping only; implementation prohibited

## Boundary

This document generalizes the specification refinement loop structure established by the iteration-2 measurement series. It does not implement machinery, does not inspect private prompt artifacts, and does not claim correctness, adequacy, approval, generation quality, semantic equivalence, defect absence, resolution truth, productivity, or outcome quality.

## Iteration-2 structural pattern

Across rounds 1-6 the repeatable structure was not a domain-specific trick but a measurement loop:

1. fixed defect-directed corpus with known baseline defects;
2. frozen plan and policy digest before generation;
3. generation under explicit guidance revision;
4. verification of candidates against a fixed executor/runtime pin;
5. counterexample, vacuity, mutation/retention, and copy-shape evidence;
6. refusal-aware exact coverage accounting;
7. composed report separating measured, refused, not-established, and excluded rows;
8. supersession-not-rewrite for evidence corrections.

The domain-specific parts were the benchmark specimens, defect definitions, guidance text, model choice, and port surface. The measurement discipline itself is domain-general in form.

## Generalization assessment

| component | domain-general? | required adaptation | non-general hazard |
|---|---|---|---|
| defect-directed corpus | yes, as a construction pattern | each domain needs independently seeded/labeled defects and negative controls | corpus labels become producer claims unless independently checkable |
| guidance evolution | yes, as a versioned intervention surface | guidance diffs must be digest-pinned and pre-registered | changing guidance mid-measurement destroys comparability |
| refusal-aware accounting | yes | refusal vocabulary and exclusion rules must be defined per generator/instrument | refusals must never be retried, imputed, or hidden in denominators |
| mutation/vacuity evidence | mostly yes | requires executable or checkable domain semantics | vacuity/mutation may be undefined or too weak in non-code domains |
| copy-shape measurement | partially | needs domain-specific canonicalization/tier definitions | syntactic copy tiers do not establish semantic copying or intent |
| counterexample classification | yes as a schema; no as fixed categories | implementation bug/spec error/missing assumption/solver limitation must be adapted to the domain | automation cannot adjudicate adequacy or intent |
| quantitative exit metrics | partially | metrics depend on repeatable cohorts and stable instrument versions | small cohorts have weak statistical power |

## Domain-general exit metric candidates

All are measurement-structure metrics, never quality claims:

| candidate metric | exact denominator | interpretation boundary |
|---|---|---|
| exact coverage rate | frozen planned rows | adopted/refused/measured/excluded accounting completeness |
| measured-row yield | frozen planned rows | how much evidence the instrument produced; not success |
| refusal incidence | frozen planned rows | cost/behavior of the generation instrument; not defect |
| resolution distribution | measured rows only | outcome distribution under fixed instrument; never correctness |
| spec-refinement evidence completeness | proposed refinements | fraction with diff/reason/evidence/approval state |
| unapproved weakening incidence | proposed weakenings | governance leakage; zero is desirable but not proof of adequacy |
| mutation-control diagnostic coverage | generated contracts/candidates | fraction evaluated by mutation/vacuity controls |
| negative-control retention | planned negative-control rows | whether instrument inflation is detectable |
| copy-tier distribution | measured candidates | instruction/compliance or natural tendency depending on guidance design |
| reproducible replay rate | measured rows with complete sidecars | independent structural replay feasibility only |

## Recommended generalization shape

Use a domain adapter contract with four explicit interfaces:

1. **corpus adapter** — emits frozen rows, defect labels, baseline artifacts, negative controls, and expected coverage;
2. **generation adapter** — emits candidate/refusal artifacts under a digest-pinned guidance revision without retries;
3. **verification adapter** — emits verification, mutation/vacuity where available, and counterexample evidence under pinned tools;
4. **report adapter** — composes exact coverage, cohort distributions, evidence gaps, and supersession records without quality promotion.

The adapter contract must state which measurements are naturalistic versus instruction-compliance measurements. It must also state which categories are machine-established, producer-declared, or not-established.

## Non-general elements that must remain local

- business adequacy, regulatory acceptability, human approval, and intended-use judgment;
- domain semantics needed to classify counterexamples;
- copy canonicalization rules;
- statistical power targets, which depend on cohort size and variance;
- any threshold for adoption or production use.

## Recommendation

Generalize the loop as a measurement framework, not as a correctness oracle. First pilot outside iteration-2 should use a small independently labeled corpus, exact coverage accounting, negative controls, and no pass/fail adoption gate. Its quantitative exit measurement should initially report distributions and evidence completeness, not a single scalar score.

## Non-goals

Do not use generalized refinement machinery to claim specification adequacy, implementation correctness, semantic equivalence, defect absence, approval, productivity, or outcome quality.
