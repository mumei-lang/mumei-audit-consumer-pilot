# Suppression provenance scoping

Date: 2026-12-05
Status: docs-first structural scoping only; implementation prohibited

## Boundary

This document scopes provenance tracking for baseline-policy and finding-suppression decisions. It does not implement machinery or claim correctness, adequacy, approval, defect presence/absence, detection, resolution, separation, semantic equivalence, lane reliability, productivity, or outcome quality.

## Problem shape

Suppression is a governance-relevant transformation: a finding exists in raw evidence but is excluded, downgraded, or baseline-matched in a report. Without provenance, consumers cannot distinguish absence of findings from suppressed findings, nor reconstruct who/what applied which rule to which finding bytes. Historical absence of rationale must remain unreconstructed friction, not be retroactively filled.

## Provenance objects

| object | required content | boundary |
|---|---|---|
| finding identity | stable finding id, source artifact digest, byte span/fingerprint where available | identity only, not defect truth |
| suppression rule | rule id/version, baseline policy digest, exact matching expression or hash family | policy identity only |
| suppression decision | decision id, finding id, rule id, decision type, actor type, created_at, rationale reference | records decision occurrence, not approval quality |
| rationale artifact | human/machine-authored reason, digest-pinned | rationale existence, not rationale adequacy |
| scope/expiry | scope type, target artifacts/cohorts, expiry/review date where present | governance metadata only |
| report effect | which report lane/count excluded or downgraded the finding | accounting trace only |
| supersession | prior/new decision pair and reason | correction history, never rewrite |

## Artifact placement options

| option | design | trade-off |
|---|---|---|
| A. decision log alongside baseline policy | one versioned suppression-decision log per policy version | simple join; may mix unrelated lanes |
| B. per-report suppression sidecar | each report carries exact suppression decisions affecting it | strong report-local accountability; duplicates shared decisions |
| C. central append-only decision journal | all suppression decisions across lanes in one journal | best longitudinal audit; requires careful lane/artifact indexing |
| D. embed in findings only | add suppression state to each finding | easy consumption; hides governance chronology and can overwrite raw finding meaning |

Recommended: **C plus B**. Keep an append-only central journal for governance chronology, and include a digest-pinned report-local sidecar listing exactly which decision ids affected that report. Raw findings remain verbatim.

## Required validation behavior

A future validator should fail closed when a suppressed finding lacks a decision id, rule digest, actor type, rationale reference, or report-effect record; when rationale is missing rather than explicitly `missing_evidence`; when decision/rule/report digests do not recompute; when raw findings are mutated; or when historical unknown provenance is silently reconstructed. Suppression counts must distinguish `suppressed_with_provenance`, `suppressed_missing_provenance`, and `unsuppressed`.

## Recommended first slice

Define `suppression-decision/v0` and `report-suppression-sidecar/v0` schemas, then create synthetic fixtures for valid provenance, missing rationale, expired scope, digest mismatch, report omission, and attempted historical rewrite. Do not backfill historical decisions unless contemporaneous evidence exists.

## Non-goals

Do not use provenance completeness as evidence that suppression was correct, adequate, approved, justified, or outcome-improving. It only makes the suppression chain inspectable.
