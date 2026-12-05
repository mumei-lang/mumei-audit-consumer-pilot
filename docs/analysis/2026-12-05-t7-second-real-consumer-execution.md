# T7 second real-consumer execution — payment ledger re-execution

Date: 2026-12-05
Status: second scored execution; supersedes interpretation of the first execution without rewriting it

## Boundary and supersession

The first execution record `2026-12-05-t7-first-real-consumer-execution.md` remains unchanged history. This document supersedes only the current operational assessment after C3/C5/C7 machinery merged. It does not rewrite or erase the first scoring.

This evidence concerns journey/path coherence and machine-checkable artifact consistency only. It does not claim implementation correctness, adequacy, approval, live defect detection, defect absence, resolution, separation, host semantic equivalence, or reviewer productivity.

## Pre-registration

Scoring criteria were committed before execution in `docs/analysis/2026-12-05-t7-second-execution-preregistration.md`: all C1-C7, same as the first execution.

## Scoring

| criterion | second score | first score | evidence |
|---|---|---|---|
| C1 gate consumption precedes review effort | established | established | `evidence/t7-second-execution/raw/gate-reading-record.json` records audit/gate reading before disposition review |
| C2 machine-verified/human-judgment partition respected | not-measurable | not-measurable | `evidence/t7-second-execution/raw/friction-log.json`; B5 reviewer-time machinery remains design-only |
| C3 every candidate reaches explicit disposition | established | not-established | `migration-candidate-list.json`, `review-record.json`, and `candidate-list-validation.stdout.json` report `verified` with one candidate and one exact disposition |
| C4 adopted `.mm` freshly verified in consumer tree | established | established | `verification-run-record.json` records exit 0/status success; `verify.stdout.json` is captured raw |
| C5 post-adoption verification operates on T4 cadence | established | not-established | `periodic-lane/run-metadata.json`, `artifacts-list.json`, and retained periodic artifact bytes capture the successful push-triggered run `47521963220` |
| C6 friction and reviewer time first-class | not-measurable | not-measurable | friction is captured in `friction-log.json`, but reviewer-time capture does not exist; this remains an honest terminal state |
| C7 suppression/reversal governance-recorded | established | not-established | `suppression-governance.json` and `suppression-governance-validation.stdout.json` report `verified`; the record honestly states that historical rationale was not reconstructed |

## Execution notes

- The journey remains a scored re-execution/review because payment-ledger adoption artifacts pre-existed.
- The first use of the new C3 machinery exposed a real schema-compatibility defect: the real CI artifact uses `mumei.migration-execution/v1`, while the initial consumer validator expected the wrong schema. That failure was captured, fixed independently in PR #182, and only then was scoring completed.
- The periodic lane evidence is the actual successful main-branch push run `47521963220`, not a local simulation.
- The governance record is a fresh temporary consumer-pilot governance decision. It does not invent who originally suppressed the historical findings or why.

## Artifact index

All raw artifact paths, byte counts, and sha256 digests are indexed in `evidence/t7-second-execution/artifact-digest-index.json`.

## Non-criteria registration

Zero findings, all-candidate adoption, semantic equivalence, defect absence, and speed were not used as success criteria.
