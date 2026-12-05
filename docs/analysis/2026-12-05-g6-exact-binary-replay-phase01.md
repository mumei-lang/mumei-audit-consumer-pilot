# G6/T6 exact-binary replay phase 0/1 design

Date: 2026-12-05
Scope: design only. This document does not implement replay, execute the pinned verifier, or change the existing byte-level consumer lanes.

## Round-2 assessment

Round-2 is the first concrete candidate for exact-binary replay because the pinned executor binary is reported still to exist outside the bundle. The round-2 bundle itself is consumer-verified in both byte/binding lanes, and its measurement manifest pins executor identity as mumei `0.7.3`, source commit `edc25008959581e34374a82fdf92a053106488ad`, binary sha256 `b2bc9b01808087994dac7b1642237d6a32d21aa291e4bfaabb4ce01c9f5bfe7f`.

That makes exact replay *potentially recoverable*, not currently executable from bundle evidence. The decisive distinction is:

- exact binary bytes may exist in a producer/orchestrator environment;
- those bytes are not present in the round-2 consumer bundle;
- a consumer cannot treat an external path or existence report as evidence until the bytes are supplied and digest-verified.

A check of the persisted round-2 consumer fixture shows no executor binary artifact, no `buggy.mm`/`fixed.mm` port source bytes, and no baseline witness `replay.json`/witness-manifest input bytes. Therefore current round-2 exact replay status is `missing_evidence`, even though the executor binary is pinned and reportedly retained elsewhere.

## Missing input closure

Exact replay requires every byte the measurement semantics consume. Round-2 already supplies candidates, baseline labels, reports, generated row/vacuity/retention artifacts, refusals, policy, and measurement manifest. It does not supply the whole execution input closure.

| Input | Round-2 state | Replay consequence |
|---|---|---|
| Executor binary bytes | sha256 pinned, bytes absent | Exact binary cannot be run. External retention must be converted into a digest-verified byte supply. |
| Port `buggy.mm` / `fixed.mm` bytes | only sha256 and producer-local paths pinned in `baseline_iteration1.json` | Consumer cannot render substitution inputs or recompute rendered digests before execution. |
| Baseline defect witness bytes and pin manifest | retention outputs are bundled, but witness inputs are absent | Consumer cannot independently evaluate baseline witness retention. |
| Invocation contract | implicit in producer implementation | Consumer would otherwise copy producer behavior rather than verify a frozen contract. |
| Platform/runtime contract | absent | Native exact-binary execution is not portable by digest alone. |
| Output stability contract | partially inferable, not explicit | Wall-clock fields are already omitted from row evidence, but replay comparison needs an explicit stable/unstable field classification. |

The executor-binary gap is necessary but not sufficient. Supplying only `/tmp/it2-mumei-build` or an equivalent binary copy would still leave port-source and witness-input gaps.

## Minimal exact replay semantics

The measurement row execution shape implied by the persisted artifacts is small:

1. read port `buggy.mm` and `fixed.mm`;
2. substitute the candidate `requires` and `ensures` into each port while preserving all other bytes;
3. write each rendered contract as `case.mm` in a clean temporary directory;
4. invoke `<pinned-binary> verify --json case.mm` with a 120 second budget;
5. classify the JSON output as `proven`, `refuted`, or `inconclusive`;
6. omit unstable wall-clock `seconds` from canonical row evidence;
7. independently evaluate the requires-witness vacuity control and pinned baseline-witness retention;
8. mechanically apply the frozen decision table and compare artifacts/reports.

A consumer implementation must reimplement orchestration and comparison independently. It may execute the pinned binary as a black-box measured object, but must not import or call producer measurement modules as its implementation.

## Phase 0 — evidence feasibility record

Phase 0 should produce a machine-readable assessment for round-2 without executing anything:

```json
{
  "schema": "mumei-audit-consumer-pilot.iteration2-exact-replay-assessment/v0",
  "bundle": "evidence/iteration2-real-bundles/round2",
  "executor_binary_sha256": "b2bc9b01808087994dac7b1642237d6a32d21aa291e4bfaabb4ce01c9f5bfe7f",
  "outcome": "missing_evidence",
  "missing": [
    "executor_binary_bytes",
    "port_source_bytes",
    "baseline_witness_input_bytes",
    "baseline_witness_pin_manifest_bytes",
    "invocation_contract",
    "platform_runtime_contract",
    "output_stability_contract"
  ]
}
```

This is a negative evidence artifact, not a failure of the round-2 measurement and not a defect in the existing consumer verification. It records exactly why exact replay is not established.

## Phase 1 — minimal implementation increment

The smallest useful increment is a replay input sidecar plus a synthetic harness rehearsal, not immediate full real execution.

### 1. Define a content-addressed replay sidecar

Add a `iteration2-replay-inputs/v0` manifest outside the producer bundle or as a future bundle extension. It must pin:

- exact executor binary bytes and executable mode requirement;
- each `port_path` with `buggy.mm` and `fixed.mm` bytes;
- each required baseline witness `replay.json` byte identity;
- the baseline defect witness manifest bytes;
- OS/architecture/libc or container/runtime requirements;
- invocation schema, timeout, environment allowlist, filesystem layout, and sandbox requirements;
- output field stability classification.

A sidecar is preferable to silently enlarging the immutable round-2 bundle: the bundle remains the original evidence artifact, while the sidecar is additive replay evidence with its own digest chain. If future rounds can package the closure directly, that is better; do not rewrite round-2 history.

### 2. Supply the retained executor as bytes, not as a path

The reportedly retained `/tmp/it2-mumei-build` binary must be copied or otherwise content-addressed, then sha256-verified against `b2bc9b01808087994dac7b1642237d6a32d21aa291e4bfaabb4ce01c9f5bfe7f`. Its original path is not evidence. If the bytes do not match, the correct outcome is `missing_evidence` or `failed` according to where the mismatch is detected; never substitute a same-source rebuild and call it exact replay.

### 3. Build a consumer-owned replay harness against synthetic inputs first

The first executable implementation should use a mock verifier binary and synthetic port/witness bytes. It should prove positive agreement and negative detection for:

- missing executor bytes;
- executor digest mismatch;
- missing port bytes;
- port digest mismatch;
- substitution outside requires/ensures;
- missing witness input bytes;
- witness digest mismatch;
- verifier outcome mismatch;
- timeout/environment failure;
- unstable-field comparison misuse;
- network or write sandbox violation.

Only after those tests exist should the real round-2 sidecar be admitted.

### 4. Run one-row canary before full replay

For real round-2, start with one adopted row whose witness provenance is complete, for example a `PY05-D01` row only after all required input bytes are present. Compare in layers:

1. input closure digests;
2. rendered source digests;
3. raw verifier outcome/status/diagnostics after the explicit stability contract;
4. vacuity artifact canonical payload;
5. retention artifact canonical payload;
6. row report classification.

A one-row agreement is evidence only for that row replay. Full-bundle `verified` requires every measured adopted row. Refused rows are outside measurement replay because there is no measured outcome to reproduce.

## Platform and sandbox boundary

Exact-binary replay must run in a consumer-created temporary copy with no network, no secrets, a clean environment, resource limits, and writes confined to a temporary output root. The pinned binary is untrusted native code even though its digest is pinned. Unsupported platform or missing runtime requirements yield `not_established`, never a pass and never a semantic failure.

Timeouts need explicit treatment. The producer budget is 120 seconds per verifier invocation, but wall-clock behavior is host-dependent. A timeout near the boundary is environmental `not_established` unless the contract declares a deterministic interpretation. The canonical artifacts already omit per-invocation `seconds`, which is the right direction for stable comparison.

## What exact replay would mean

If the full closure is supplied and every row agrees, `verified` would mean:

> a consumer-owned orchestration harness observed the exact pinned binary reproducing the machine-checkable measurement transcript under the declared replay environment.

It would still not mean correctness, adequacy, approval, resolution, separation, detection, semantic equivalence, honest actor identity, truthful timestamps, complete access logs, uniform-blind generation, correct build provenance, or verifier correctness. Exact-binary replay reduces transcription/orchestration trust; it does not validate the semantics of the verifier or the semantic quality of candidates.

## Recommended next step

Create the phase-0 assessment artifact and sidecar schema as separate consumer evidence work. In parallel, producer-side persistence should export the exact input closure for round-2 without mutating the original bundle. Do not implement real replay until the sidecar proves that executor, port, and witness bytes all digest-match their declared identities.
