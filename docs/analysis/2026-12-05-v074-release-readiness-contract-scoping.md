# v0.7.4 release-readiness contract scoping

> Renamed from `2026-12-05-v10-productization-contract-scoping.md` on 2026-12-06 per user versioning policy: next planned tag is v0.7.4 — no v0.8.0, no v1.0. Content targets v0.7.4 readiness, not v1.0-grade productization. Rename only; no historical rewrite of substance.

Date: 2026-12-05
Status: docs-first design input only; no release tag recommendation or implementation

## Boundary

This document inventories consumer-view contract elements needed before a v0.7.4 release-readiness decision. It does not implement machinery, assign a release tag, or claim correctness, adequacy, approval, production readiness, semantic equivalence, defect absence, lane reliability, productivity, or outcome quality. The tag decision remains a user decision.

## Consumer-view contract inventory

| contract element | current state | consumer-view assessment | remaining gap before tag decision |
|---|---|---|---|
| schema registry completeness | multiple schemas/profiles exist across consumer-pilot, mumei, mumei-demo, and mumei-lean | partial | no single versioned registry enumerating schema ownership, compatibility profile, lifecycle, and consumer validation entrypoint |
| acceptance vocabulary | versioned mapping profile phase 1 merged | partial | consumer spelling canonicalization phase 2 and producer/scenario comparison fixtures remain open |
| evidence join bridge | additive join schema and fail-closed validator merged | partial | no real row-level join because mumei-side source/runtime/provenance keys are absent or unpinned |
| weekly lane evidence accumulation | capture/validation machinery and gap-closure design exist | gap | first scheduled observation and several comparable observations are not yet accumulated |
| measurement series exit criteria | rounds 1-6 measured; round-7 pre-registration/design in progress | gap | round-7 execution/measurement and domain-general exit thresholds are not established |
| adoption noise model | taxonomy/design input exists | partial | longitudinal repeated measurements are too sparse for quantitative thresholds |
| digest reporting discipline | runbook merged and used in recent reports | established for reporting identity | broader attestation/authenticity policy is out of scope |
| CI lane coverage | consumer-pilot validators/tests are mechanically registered | established for current consumer-pilot scope | does not prove test correctness or cross-repo coverage |
| T7 consumer journey evidence | fifth execution evidence-complete for defined criteria | established for current T7 scope | longitudinal repeat/fixture series still needed for process stability assessment |
| semantic-copy consumer validation | canonical compatibility profile implemented | partial | round-7 lane-aware real-artifact validation still pending |
| suppression provenance | scoping document merged | gap | schemas, decision journal, report sidecars, fixtures, and migration policy absent |
| B5 instrumentation | scoping document merged | gap | event envelope/schema, validators, and pipeline integration absent |
| clean journey fixtures | phase 1 implementation merged as an independent workstream | partial | synthetic clean/deviation fixture matrix and longitudinal fixture series not yet complete |

## Contract meaning

For v0.7.4 release readiness, a consumer contract should mean only that artifact identity, schemas, validation behavior, evidence boundaries, versioning, and failure modes are stable enough for independent consumers to fail closed. It must not mean business adequacy, correctness, production approval, semantic equivalence, or absence of defects.

## Minimum contract elements before user tag decision

1. **versioned schema registry** — exact schema ids, owning repo/path, current version, deprecation policy, validator entrypoint, compatibility profile, and digest-pinning rule.
2. **acceptance vocabulary contract** — mapping profile plus canonical future consumer spelling policy, with historical verbatim preservation.
3. **evidence join contract** — bridge schema plus at least one real newly generated join path, or an explicit documented non-goal if mumei-side keys remain unavailable.
4. **operational evidence accumulation** — weekly lane first observation plus enough repetitions to distinguish machinery failure from one-off environment noise.
5. **measurement exit governance** — exact metrics, denominators, confidence/power treatment, refusal handling, lane non-pooling, and stop conditions fixed before final series measurement.
6. **noise/process stability evidence** — repeated comparable T7 or adoption-process observations using unchanged machinery.
7. **provenance and instrumentation minimums** — suppression decision provenance and pipeline event envelope sufficient to distinguish missing evidence from absence of events.
8. **consumer compatibility profiles** — versioned validation profiles for every producer artifact family accepted by consumers.

## Suggested tag-readiness decision structure

Do not collapse readiness into a scalar score. Present the user with a matrix of `established`, `partial`, `gap`, and `out_of_scope` for each contract element, with exact evidence references and open PR/design links. A tag decision can then be an explicit human governance act. Recommended interpretation:

- `established`: machinery/evidence exists for the current narrow scope;
- `partial`: machinery exists but real-data accumulation or integration is incomplete;
- `gap`: required contract object is absent;
- `out_of_scope`: explicitly not part of v1.0, with consumer-facing boundary text.

## Non-goals

Do not use this inventory as a release approval, production-readiness certification, correctness proof, adequacy judgment, semantic-equivalence claim, defect-absence claim, or outcome-quality claim.
