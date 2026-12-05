# Weekly lane first-observation preparation design

Date: 2026-12-05
Status: design only; no weekly lane execution or observation result is claimed

## Boundary

This document defines machinery, scoring, and artifact retention for the first weekly lane observation. It does not claim that the lane ran, passed, detected anything, or is operationally adequate. Round-5 measurement outcomes are excluded.

## Trigger and pre-registration

The first observation must be pre-registered before reading the run result. Pre-registration artifact fields:

- observation id and scheduled run id/url when known;
- lane inventory expected at observation time: Lean E2E weekly lane and sigsum monitor lane;
- scoring rubric version;
- allowed evidence sources;
- exact fail-closed conditions;
- observer actor type (`automation`, `human`, or mixed) and independence boundary.

If the schedule does not fire, the observation result is `not_established`, not failure of the lanes.

## Evidence to capture at occurrence time

Capture immutable raw artifacts before interpretation:

1. workflow run metadata: run id, attempt, triggering event, start/end timestamps, workflow ref/sha, conclusion;
2. job list and per-job conclusions;
3. logs or artifact digests needed to distinguish infrastructure failure, test failure, timeout, credential/network failure, and lane-product failure;
4. workflow file bytes at the triggering ref and their digest;
5. dependency/toolchain versions material to interpretation;
6. any uploaded artifacts with sha256 and byte counts;
7. a capture manifest binding all above digests.

Secrets must never be copied. Record only whether required secrets were configured.

## Scoring rubric

Score each lane independently as one of:

- `observed_success`: run completed and all required jobs succeeded;
- `observed_lane_failure`: lane executed and a lane-owned check failed;
- `infrastructure_failure`: runner/network/credential/provisioning failure prevented meaningful execution;
- `not_established`: no run, missing evidence, malformed capture, or inability to classify;
- `not_applicable`: lane intentionally absent or disabled by documented configuration.

The first observation is frequency-1 process evidence only. It must not be extrapolated to reliability, correctness, defect absence, or operational adequacy.

## Consistency checks

The observation validator should fail closed when:

- workflow bytes cannot be digest-pinned;
- run metadata and log/artifact references diverge;
- conclusion is read before raw capture completes;
- infrastructure and lane-owned failure are conflated;
- missing secrets are represented as lane failures;
- artifacts are rewritten after scoring.

## Artifact layout

Recommended additive layout:

```text
evidence/weekly-lane-observations/<date-or-runid>/
  pre-registration.json
  capture-manifest.json
  workflow-run.json
  jobs.json
  artifact-inventory.json
  scoring.json
```

Every file gets sha256 and byte count in `capture-manifest.json`. Any later analysis is a new superseding artifact, never a rewrite.

## Minimal machinery

1. collector script reading GitHub Actions metadata and writing raw JSON;
2. validator enforcing exact schema keys, digest closure, classification vocabulary, and fail-closed conditions;
3. analysis template separating observation facts from interpretation;
4. weekly recurrence bookkeeping: first observation plus missed-run detection.

## Decision outputs

The first observation should answer only:

- did the scheduled lane produce inspectable evidence?
- was each lane classifiable under the rubric?
- what machinery gaps prevented classification?

It must not decide roadmap completion by itself. Roadmap Phase 0 remains open until the result is persisted and independently re-checkable.
