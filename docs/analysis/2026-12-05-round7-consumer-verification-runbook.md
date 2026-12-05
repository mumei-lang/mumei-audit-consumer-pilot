# Round-7 consumer verification runbook

Date: 2026-12-05
Status: preparation runbook only; no round-7 consumer verification executed

## Boundary

This runbook defines consumer-side structural verification for lane-separated round-7 evidence. It does not verify current round-7 artifacts, inspect candidate quality, or claim correctness, adequacy, approval, measurement truth, semantic equivalence, copy intent, defect absence, resolution truth, lane effectiveness, productivity, or outcome quality.

## Inputs and lane discipline

Accept exactly two lane-scoped evidence bundles: `protection` and `naturalistic` (the measurement lane). Treat lane identity as closed-set metadata. Do not pool denominators unless a pooled estimand was pre-registered. If an artifact lacks lane identity, the consumer may use the containing bundle lane only when that bundle is byte-pinned as a lane-scoped unit; otherwise fail closed as `not_established`.

Never pair rows across lanes at row level for inference. Cross-lane comparison is permitted only as pre-registered cohort-level aggregate contrasts. Row-level pairing, row-level outcome subtraction, specimen-level narrative matching, or cross-lane candidate reuse is fail-closed.

## Per-lane verification chain

Run the following independently for each lane bundle. A failure in one lane must not be hidden by success in the other.

1. **stage 0 input closure** — verify bundle/sidecar byte existence, exact schemas, digest recomputation, lane identity, guidance digest, corpus digest, machinery revision, freeze handoff, and refusal-aware coverage inputs.
2. **stage 1 decision-table replay** — independently reapply the frozen classification table to measured rows; compare producer labels as transcripts, never truth. Verify exact row coverage and redact classification values in reports.
3. **stage 2 exact executor replay closure** — verify executor/z3/input/runtime pins and digest-pinned replay inputs. Missing bytes are `missing_evidence`, never inferred success.
4. **stage 3 witness/retention/sidecar closure** — verify witness manifests, retention artifacts, vacuity inputs, sidecar digest closure, and exact row-key accounting.
5. **stage 5 composed-report consistency** — verify report rows/tables/denominators/transcription consistency against digest-pinned rows. This is Markdown/table/prose consistency only, never semantic correctness.
6. **exact coverage validation** — per lane, adopted and generation-refused sets must be disjoint and union exactly to the frozen 87-row plan. Refused rows are excluded from measured denominators without being treated as failures or successes.
7. **negative-control and power transcription** — verify negative-control rows and zero-power cohorts are transcribed exactly. Zero-power is zero-power, not negative evidence.

## Lane-contrast endpoint consumer recomputation

The pre-registered primary endpoints are cohort-level contrasts only. Consumer recomputation must:

1. resolve the exact pre-registered endpoint definitions and denominators from the pinned round-7 pre-registration/freeze artifacts;
2. recompute each endpoint independently from digest-pinned lane-local aggregate counts;
3. confirm both lanes use the same frozen corpus row universe and cohort definitions;
4. confirm measurement-label separation (`instruction_compliance` for protection and the pre-registered naturalistic/measurement label for the measurement lane);
5. fail closed if a row-level pairing key, cross-lane row subtraction, pooled denominator, imputed denominator, or unregistered post-hoc endpoint is required to reproduce a reported contrast;
6. report endpoint values as recomputed process/statistical transcriptions, never as evidence of semantic superiority, generation quality, correctness, or outcome quality.

If the endpoint cannot be recomputed because lane-local aggregate inputs are absent or ambiguous, record `not_established`; do not reconstruct from prose.

## Required consumer output shape

Produce one lane section per lane plus a separate lane-contrast section. Each lane section must carry lane id, input digests, validator versions, exact coverage accounting, per-stage outcome, problems, and boundary. The contrast section must carry only pre-registered cohort-level endpoint recomputations and explicit power/denominator notes. Any missing lane section, pooled-only result, or row-level pairing evidence makes the overall structural outcome `not_established`.

## Non-goals

Do not use endpoint direction, refusal rates, adoption rates, copy-tier rates, or verification outcomes to claim instruction effectiveness, natural model tendency, semantic equivalence, copy intent, correctness, adequacy, approval, defect absence, productivity, or outcome quality.
