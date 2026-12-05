# T7 C2/C6 structural boundary and human-reviewer runbook

Date: 2026-12-05
Status: design boundary and future execution runbook; no execution result is created or revised here

## Boundary

This document is adoption-measurement design evidence only. It never claims correctness, adequacy, approval, live defect detection, defect absence, productivity, resolution, separation, or semantic equivalence. It does not rewrite the T7 first, second, or third execution records.

## Structural boundary: why C2 cannot be established by automation-only execution

C2 concerns an **independent human reviewer partition**: whether a human reviewer, structurally separated from generation/automation authorship, can review adoption evidence with time and intervention capture. An automated or agent-assisted execution can make C2 **measurable** by emitting well-formed reviewer-time events, but it cannot make C2 **established** when no independent human reviewer partition exists. That is not a defect in the consumer machinery and not a failed review; it is a structural boundary of the measurement design.

T7 third execution therefore correctly scored C2 as `not-established` even though reviewer-time logs validated. Treating agent-generated `human_reviewer` role labels as human participation would be evidence laundering: actor labels are recorded vocabulary, not proof of human independence.

## Contrast: why C6 could become established

C6 concerns friction capture and observability of the executed journey. Once B5 logging machinery existed, the third execution captured structured events, artifact references, elapsed seconds, interventions, and friction tags in a form the consumer validator could re-check. C6 became `established` because the measurement target was process capture, not human independence. This does not mean the journey was frictionless, fast, correct, or productive.

The contrast is sharp:

| criterion | measurement target | automation-only execution can measure shape? | automation-only execution can establish? |
|---|---|---:|---:|
| C2 | independent human reviewer partition | yes | no |
| C6 | friction/process capture | yes | yes, if capture is complete and validated |

## Human-reviewer execution runbook

Use this procedure only when a real independent human reviewer participates. Any missing step is `not-established` or `not-measurable`; never backfill.

1. **Pre-register before exposure**: commit the scoring criteria, reviewer independence definition, prohibited outcome knowledge, required sections, and stop conditions before the reviewer sees any artifact.
2. **Verify independence at start**: record reviewer identity only to the minimum granularity approved for the study; record role separation from generation/automation authorship. Do not record credentials or private identifying data.
3. **Start B5 capture before artifact exposure**: `session_start` must be the first event, followed by runbook `section_start` events in execution order.
4. **Keep artifacts digest-pinned at capture time**: every gate reading record, review record, adoption manifest, verification output, and reviewer note must be captured when produced, with byte count and sha256 where applicable.
5. **Record interventions honestly**: use `none`, `read_only`, `manual_edit`, `manual_override`, `escalation`, or `abandonment`; never relabel agent assistance as independent human review.
6. **Record friction at occurrence time**: emit `friction_observed` with structured tags and a concise note. Silence is not zero friction unless the runbook explicitly required a friction observation opportunity and none occurred.
7. **Close sections in order**: every `section_start` must have a matching `section_end`; sequence numbers and elapsed seconds must remain monotonic.
8. **End with `session_end` and validate immediately**: run the B5 validator on the append-only JSONL, retain stdout JSON, and digest-pin raw logs plus validation output.
9. **Score only from captured evidence**: C2 may be `established` only if the independent human partition and required reviewer-time evidence are both present; malformed or missing logs remain `not-measurable`/`not-established` rather than being repaired retroactively.

## Non-criteria

Zero findings, adoption of all candidates, semantic equivalence, defect absence, reviewer speed, and reviewer agreement with automation are not success criteria. C2 establishment is evidence about independent human review participation and capture, not approval quality or correctness.
