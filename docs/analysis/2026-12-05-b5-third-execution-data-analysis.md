# B5 reviewer-time/friction data analysis — T7 third execution

## Scope and boundary

This document analyzes the actual B5 artifacts captured during the T7 third execution:

- `evidence/t7-third-execution/raw/reviewer-time-events.jsonl`
- `evidence/t7-third-execution/raw/reviewer-time-closeout.json`
- `evidence/t7-third-execution/raw/reviewer-time-validation.stdout.json`
- `evidence/t7-third-execution/raw/friction-log.json`

This is process/friction evidence only. It is never correctness, adequacy, approval, productivity, defect absence, live defect detection, resolution, separation, or semantic-equivalence evidence. Speed is a T7 non-criterion and is not used as a success criterion here.

## Input validation state

`reviewer-time-validation.stdout.json` reports `outcome: verified`, zero problems, 13 events, one friction event, and events digest `86cd2d17bb6ec478097b26b3bde95a3c7e794cd24a787af7d10255eb1261526b` at 4,370 bytes. This validates structural/log-format invariants only.

## Observed section timing

The events use cumulative `elapsed_seconds` since session start. Derived per-section durations are:

| runbook section | start seconds | end seconds | derived duration seconds | closeout reported seconds |
|---|---:|---:|---:|---:|
| gate_reading | 0.000 | 0.003 | 0.003 | 0.003 |
| candidate_list_reconciliation | 0.003 | 0.042 | 0.039 | 0.042 |
| candidate_disposition_review | 0.042 | 0.080 | 0.038 | 0.080 |
| post_adoption_verification | 0.080 | 0.362 | 0.282 | 0.362 |
| governance_record_review | 0.362 | 0.412 | 0.050 | 0.412 |

Largest derived durations were `post_adoption_verification` (0.282 seconds) and `governance_record_review` (0.050 seconds). These are automation-assisted wrapper timings, not human reviewer effort measurements. They must not be interpreted as speed, productivity, ease-of-use, or adoption-quality evidence.

## Closeout semantic gap

The closeout field `section_actor_elapsed_seconds` reports the section-end cumulative timestamp, not the derived duration within the section, for every section after `gate_reading`. Example: `post_adoption_verification` ran from 0.080 to 0.362 seconds (0.282 seconds), but closeout reports 0.362 seconds.

This is a machinery interpretation hazard: a consumer can easily read the closeout as per-section effort even though the current event schema uses cumulative elapsed time. The validator is structurally verified, but the closeout metric name does not make the cumulative-vs-duration distinction explicit.

## Friction distribution

Structured B5 events contain exactly one `friction_observed` event:

- section: `governance_record_review`
- tag: `historical_suppression_rationale_unavailable`
- intervention: `read_only`
- artifact references: none

The separate prose friction log records three frictions:

1. adoption artifacts pre-existed; third execution remains a scored re-execution/review journey
2. reviewer-time events were captured by an automation-assisted wrapper with actor roles recorded
3. original historical suppression rationale remains unavailable

Thus there is one machine-structured friction event and three prose friction records. They overlap but are not digest-linked or count-reconciled by machinery.

## Event-use observations

- 13/13 events are well formed under the validator.
- 13/13 events use intervention `read_only`.
- 0/13 events carry artifact references.
- 5 sections have start/end pairs; no unmatched section pair exists.
- 1 session start and 1 session end exist.
- Actor role is recorded as `human_reviewer`, while the execution friction log states the wrapper was automation-assisted. The actor-role field is therefore a declared process label, not evidence of independent human judgment.

## Machinery improvement points

Priority order:

1. **Split cumulative time from section duration**: record both `session_elapsed_seconds` and derived `section_duration_seconds` in closeout, or rename the existing aggregate so cumulative timestamps cannot be mistaken for effort.
2. **Pin artifact references at capture time**: 0/13 events had artifact references. Section end events should reference the digest-pinned artifact produced or consumed in that section where one exists.
3. **Reconcile structured and prose friction**: add a digest/reference link from `friction_observed` events to prose friction-log entries, or make the prose log fully structured.
4. **Clarify actor-role provenance**: distinguish declared actor role, automation-assisted capture wrapper, and independently verified human reviewer identity. Do not let `actor_role: human_reviewer` alone support C2.
5. **Record intervention semantics**: all events were `read_only`; if future executions edit, rerun, repair, or reconstruct artifacts, intervention values need controlled vocabulary and per-section accounting.
6. **Keep speed outside success criteria**: timing data may inform machinery usability analysis, but lower time must never be scored as adoption success.

## Consequence for T7 criteria

The artifacts make C2/C6 measurable as process capture, but they do not make C2 established. C6 can be established only in the narrow sense that friction/time capture exists and validates. This analysis does not change the T7 third execution score and does not rewrite its record.
