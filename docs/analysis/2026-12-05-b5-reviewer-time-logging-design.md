# B5 reviewer-time logging design memo

Date: 2026-12-05
Status: design only — implementation deferred

## Purpose

Make T7 C2/C6 measurable without turning reviewer effort into a success/failure quality metric. The design captures reviewer time, intervention type, and friction as first-class provenance so adoption cost and human/machine partition can be evaluated honestly.

## Boundary

Reviewer-time records are process evidence only. They never imply correctness, adequacy, approval, defect absence, detection, resolution, separation, or semantic equivalence. Less time is not success; more time is not failure.

## Provenance requirements

1. Capture events as they happen; no post-hoc reconstruction.
2. Store immutable append-only JSONL events plus a digest-pinned closeout manifest.
3. Record actor role (`human_reviewer`, `automation`, `agent_assistant`) separately from identity. Personal identity is optional and never required for validation.
4. Use monotonic elapsed seconds inside a review session; wall-clock timestamps are metadata, not replay truth.
5. Every derived summary must be mechanically recomputed from event bytes.

## Event schema v0 sketch

Each line is one JSON object:

```json
{
  "schema": "mumei-audit-consumer-pilot.reviewer-time-event/v0",
  "session_id": "opaque-review-session-id",
  "sequence": 3,
  "event": "section_end",
  "runbook_section": "candidate_disposition_review",
  "candidate_id": "payment_ledger.split_cents",
  "actor_role": "human_reviewer",
  "elapsed_seconds": 141,
  "intervention": "manual_edit",
  "friction_tags": ["missing_candidate_list"],
  "artifact_references": [{"path": "evidence/.../review-record.json", "sha256": "..."}],
  "note": "short factual note"
}
```

Required fields: `schema`, `session_id`, `sequence`, `event`, `runbook_section`, `actor_role`, `elapsed_seconds`. Optional fields must be nullable or absent according to exact schema; duplicate keys are invalid.

## Runbook sections

Minimum sections:

- `gate_reading`
- `candidate_list_reconciliation`
- `candidate_disposition_review`
- `manual_contract_edit`
- `post_adoption_verification`
- `governance_record_review`
- `closeout`

Machine-only sections are tagged `automation` and must not be silently merged into human reviewer time.

## Vocabulary

`event`: `session_start`, `section_start`, `section_end`, `artifact_capture`, `friction_observed`, `session_end`.

`intervention`: `none`, `read_only`, `manual_edit`, `manual_override`, `escalation`, `abandonment`.

`friction_tags` are open strings, but closeout groups them into stable categories: `missing_artifact`, `schema_mismatch`, `tooling_failure`, `unclear_runbook`, `credential_or_permission`, `manual_reconstruction_required`, `other`.

## Closeout manifest

A session closeout manifest pins the JSONL digest and byte count, verifies monotonic sequence numbers, summarizes elapsed seconds by `(runbook_section, actor_role)`, counts interventions/friction tags, and references artifact digests. It does not infer whether the partition was respected; it only supplies evidence for scoring C2/C6.

## Minimal validator checks

- strict JSON and duplicate-key rejection;
- exact schema keys and vocabulary validation;
- contiguous sequence numbers;
- monotonic nondecreasing elapsed seconds;
- exactly one `session_start` before all sections and one `session_end` after them;
- every `section_end` has a matching prior `section_start`;
- artifact references have 64-hex digests and existing byte counts when local files are present;
- summary totals recompute exactly from events;
- missing optional human identity never fails validation.

## Failure honesty

If events are absent or incomplete, C2/C6 remain `not-measurable` or `not-established`; machinery must not backfill estimated time. If automation performs work inside a nominally human section, the event stream must preserve that fact rather than reclassify it later.

## Implementation increments

1. JSONL schema, closeout manifest schema, and validator with synthetic positive/negative fixtures.
2. Runbook wrapper that emits start/end/friction events around existing consumer-pilot adoption steps.
3. Integration into T7 execution evidence capture and scoring docs.
4. Optional visualization only after the validation lane is stable.

## Non-goals

- no screen recording or keystroke monitoring;
- no reviewer productivity scoring;
- no inference of semantic correctness from time spent;
- no retroactive fabrication of missing historical time logs.
