# T7 first real-consumer execution scoring

Date: 2026-12-05
Pre-registration: `docs/analysis/2026-12-05-t7-first-execution-preregistration.md` committed before execution in the same draft PR sequence.
Journey: payment-ledger starter-template adoption surface in `mumei-audit-consumer-pilot`.
Supersession: initial publication; corrections must supersede, never rewrite.

## Scope and honest framing

The payment-ledger adoption artifacts already existed in this repository. This execution is therefore a scored re-execution/review journey against the T7 criteria, not the first historical adoption of the template. That limitation is recorded as friction rather than hidden.

Nothing here is correctness, adequacy, approval, detection, resolution, separation, defect-absence, or semantic-equivalence evidence.

## Criterion scores

| criterion | score | verbatim evidence reference | basis |
|---|---|---|---|
| C1 gate consumption precedes review effort | established | `evidence/t7-first-execution/raw/gate-reading-record.json` | gate reading record timestamp precedes `review-record.json`; observed tier `T-alloc`; ordering field: `gate read before candidate disposition review in this scored execution` |
| C2 machine-verified / human-judgment partition respected | not-measurable | `evidence/t7-first-execution/raw/time-log.json` | `b5_logging_available` is `false`; no reviewer-time partition measurement exists |
| C3 every candidate reaches explicit disposition | not-established | `evidence/t7-first-execution/raw/review-record.json`; `evidence/t7-first-execution/raw/friction-log.json` | review record has explicit `adopt-with-edits` for `payment_ledger.split_cents`, but no fresh candidate-list artifact was available for count consistency cross-check |
| C4 adopted `.mm` freshly verified in consumer tree | established | `evidence/t7-first-execution/raw/verification-run-record.json`; `evidence/t7-first-execution/raw/verify.stdout.json` | fresh local consumer-tree run exited 0 with status `success`; host drift check matched both manifest hashes |
| C5 post-adoption verification operates on T4 cadence | not-established | `.github/workflows/mumei-post-adoption.yml`; `evidence/t7-first-execution/raw/friction-log.json` | per-change workflow exists, but no periodic re-verification schedule was found and workflow dispatch attempts returned HTTP 403 |
| C6 friction and reviewer time first-class | not-measurable | `evidence/t7-first-execution/raw/friction-log.json`; `evidence/t7-first-execution/raw/time-log.json` | friction was recorded, but B5 reviewer-time machinery is absent, so the time component is not measurable |
| C7 suppression/reversal governance-recorded | not-established | `audit-baseline.json`; `evidence/t7-first-execution/raw/friction-log.json` | baseline suppression fingerprints exist, but no explicit suppression/reversal governance record was found in the consumer repository |

## Raw friction recorded verbatim

- B5 reviewer-time logging machinery absent; only manual timestamps could be captured
- consumer repository did not carry migration-recommendation-gate.json at root; gate had to be read from the producer template checkout
- workflow_dispatch for mumei-post-adoption.yml and mumei-audit.yml returned HTTP 403 resource-not-accessible, so CI retrigger could not be created from this session
- payment-ledger adoption artifacts pre-existed in the consumer repository; this execution is a scored re-execution/review journey, not the first historical adoption
- local reproduction of the composite audit action is documented as outside the ten-minute consumer path; no fresh candidate-list artifact was available locally

## Non-criteria compliance

Zero findings, all-candidate adoption, semantic equivalence, defect absence, and speed were not used as success criteria. The single `established` C4 result is only fresh verification of the adopted `.mm` input in this tree, not host semantic equivalence.

## Artifact digest index

The machine-readable digest index is `evidence/t7-first-execution/artifact-digests.json`.
