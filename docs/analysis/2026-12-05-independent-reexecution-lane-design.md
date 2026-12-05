# Independent re-execution lane design

Date: 2026-12-05
Scope: analysis only. This document does not implement a lane, change bundle schemas, or weaken the existing byte-level consumer re-checks.

## Purpose and relationship to the byte re-check lanes

The current measurement and generation lanes are byte/binding re-checks. They establish that the bundle is internally consistent: schemas are exact, references resolve, digests recompute, frozen-plan bindings agree, report rows mechanically reapply the frozen decision table, and evidence-class boundaries are coherent. They do not establish that the producer's measurement execution actually produced those outcomes.

An independent re-execution lane would attack a different question:

> Given the frozen plan, candidates, baseline artifact, policy bytes, and pinned verifier identity, can a consumer-owned measurement harness independently execute the measurement procedure and reproduce the producer's machine-checkable outputs?

This must be an additional lane, not a replacement or strengthening of the existing lanes. The byte lanes remain necessary because they validate packaging, strict resolution, frozen-plan binding, invalidation demotion, and evidence-class coherence even when re-execution is unavailable. Re-execution adds replay agreement evidence only; it never turns outcomes into correctness, adequacy, approval, detection, separation, resolution, or semantic-equivalence evidence.

A suggested result vocabulary is:

- `verified`: the bundle prerequisites are valid, every required replay input is present, the consumer-owned replay completes, and all in-scope outputs agree under the comparison contract.
- `failed`: replay completes far enough to compare and finds a deterministic output/digest disagreement.
- `not_established`: replay cannot complete, the comparison contract cannot be applied, environmental nondeterminism prevents a decisive result, or producer-side invalidation/incompleteness means there is no complete measurement to replay.
- `missing_evidence`: required replay bytes or metadata are absent before execution starts, most importantly executor binary bytes.

`verified` would mean replay agreement under the declared environment only. It would not mean the verifier binary is correct, honestly built, or semantically adequate.

## Independence requirement

The re-execution lane cannot call `measure_iteration2.py` or other producer orchestration code as its implementation. That would be producer re-running, not independent consumer verification. The lane needs a consumer-owned implementation of the measurement orchestration spec: input validation, candidate/port substitution, invocation ordering, vacuity/retention evaluation, decision-table application, artifact writing, and digest transcription.

The pinned mumei binary may be executed as a black-box verifier because it is the measured object identity, but that execution must be sandboxed and treated as untrusted code. Consumer independence here means independent orchestration and comparison, not independence of the verifier implementation itself. Stronger independence requires proof-certificate validation or a second verifier implementation, discussed below.

## Required artifact and metadata contract

Current round-1 bundles already contain much of the measurement input/output evidence: frozen plan, candidate manifest and bytes, baseline iteration-1 artifact, policy document, reports, vacuity artifacts, retention artifacts, and row evidence. They do not contain all replay prerequisites.

| Requirement | Why needed | Current gap / design consequence |
|---|---|---|
| Executor binary bytes or a resolvable byte supply | Exact-binary replay cannot occur from a sha256 alone. | Round-1 pins binary sha256 but does not bundle the binary. A future bundle should carry an `artifact://executor/binary` artifact or an explicit content-addressed sidecar fixture. Missing bytes must be `missing_evidence`, never failure or verification. |
| Exact invocation contract | Consumer must reproduce command lines, argument order, working directory layout, input file placement, timeout/budget policy, and output extraction rules. | Add a machine-readable invocation manifest rather than inferring behavior from producer code. |
| Platform/runtime manifest | Native binaries depend on OS, architecture, libc, dynamic libraries, CPU features, environment variables, and resource limits. | Record platform triple, required dynamic dependencies, environment allowlist, memory/time limits, and filesystem layout. Consumer must fail closed on unsupported platforms. |
| Input closure manifest | Replay must know every byte input, including baseline ports and witnesses. | Most inputs are already digest-pinned, but the replay contract should enumerate closure and forbid undeclared network or host-file reads. |
| Output comparison contract | Exact byte equality is too strong if outputs contain paths, timings, or platform-specific diagnostics. | Every artifact field must be classified as stable bytes, canonical semantic content, or explicitly unstable. Unstable fields need schema-declared normalization; silent normalization is prohibited. |
| Executor provenance manifest | Consumers need to distinguish exact-binary replay from source-rebuild behavioral replay. | Include source commit, version, binary sha256, build mode, toolchain/container digest where available, and whether binary bytes are retained. |
| Proof certificates where available | Independent certificate validation can reduce trust in raw verifier output transcription. | Current row evidence is raw verifier output and substitution digests, not a complete certificate chain. Certificate emission/validation is a separate artifact upgrade. |

## Executor reproducibility requirements and the #616 constraint

[mumei-demo#616](https://github.com/mumei-lang/mumei-demo/pull/616) established that the round-1 pinned binary is an in-session, non-reproducible build. Rust binaries embed build-environment paths; cross-machine builds of the same `source_commit` generally produce different `binary_sha256` values. The digest is therefore a per-execution byte binding, not reusable build provenance.

The re-execution design must keep three identities separate:

1. **Exact-binary identity**: the exact bytes whose sha256 is pinned in the frozen plan. Historical replay requires those exact bytes. They cannot be reconstructed from source.
2. **Source identity**: `source_commit` plus version. This is the durable comparison key across executions, but it is producer-declared build provenance unless independently built and compared.
3. **Behavioral identity**: the outputs a verifier produces for pinned inputs. A rebuilt binary may reproduce behavior even when its bytes differ.

Therefore:

- Never expect a rebuilt binary to reproduce the round-1 binary digest. Digest mismatch after rebuild is not evidence of tampering; it is the normal consequence of non-reproducible builds.
- Never claim exact executor authenticity from a behavioral match alone. A behaviorally equivalent rebuild does not prove which bytes the producer executed.
- Never compare cross-machine executions by binary digest. Compare source commit and behavioral outputs under the explicit comparison contract.
- If exact historical replay is desired, retain and supply the original binary bytes. If those bytes are unavailable, exact-binary replay is permanently `missing_evidence` for that bundle.
- If future reproducible-build machinery exists, multi-builder digest agreement can become a separate authenticity lane. Until then it is out of scope.

## Replay modes

### Mode A: exact-binary replay

Inputs: exact retained binary bytes, bundle input closure, invocation manifest, platform/runtime manifest.

The consumer copies inputs into a clean temporary root, verifies every digest before execution, runs the binary through a consumer-owned sandboxed harness, and compares outputs. This is the strongest replay mode available for round-1 because it tests whether the same binary bytes reproduce the measurement transcript.

Trust gained: producer transcript consistency with independently observed execution of the exact pinned bytes.

Residual trust: binary correctness, build provenance, sandbox completeness, solver correctness, and whether the producer actually ran those same bytes in the original measurement.

### Mode B: source-rebuild behavioral replay

Inputs: exact source commit, reproducible source checkout, locked toolchain/container as far as practical, bundle input closure.

The consumer or an independent builder rebuilds the verifier and compares behavior, not binary digest. This tests cross-machine behavioral reproducibility and can detect host-specific or transient outcomes.

Trust gained: behavioral reproducibility of the source revision under independent build/run conditions.

Residual trust: compiler/toolchain correctness, source-to-binary correctness, and verifier semantic correctness. This mode cannot validate the original execution's exact binary identity under #616.

### Mode C: proof-certificate validation

If each verifier invocation emits machine-checkable proof certificates, the consumer can independently validate certificate digests, freshness, source binding, and proof payloads. Ideally certificate validation uses a consumer-owned implementation or at least two independently built verifier binaries.

Trust gained: stronger evidence that verdicts are bound to the exact input artifacts and verification records rather than merely transcribed.

Residual trust: certificate format correctness, verifier proof rules, solver soundness, and the implementation of the certificate validator. `mumei verify-cert` executed as a producer binary is useful corroboration but is not fully independent validation.

### Mode D: cross-implementation verification

A second independently implemented verifier or proof checker would address verifier correctness rather than replay consistency. This is the strongest long-term direction but also the largest project. It should not be conflated with replay: two equal outputs from the same codebase do not prove correctness.

## Fail-closed boundary

The lane must fail closed in at least these cases:

- executor binary bytes or other required input bytes are absent;
- platform/runtime requirements are unsupported or underspecified;
- input digest or frozen-plan binding mismatch exists before execution;
- the invocation contract is missing, ambiguous, or requires host paths/network/secrets;
- the process exits abnormally, exceeds limits, writes outside the sandbox, or attempts network access;
- any output artifact needed for comparison is absent or malformed;
- unstable output fields are normalized without an explicit schema rule;
- repeated replay gives inconsistent outcomes where the contract requires determinism;
- an invalidation record or incomplete measurement means no complete producer outcome exists to reproduce.

A timeout or resource-sensitive outcome is especially important: wall-clock budgets are not naturally cross-machine stable. The lane may report environmental `not_established` when a timeout boundary is plausibly host-dependent. It must not silently rerun until agreement appears, and it must not treat one lucky agreement as stronger evidence than the contract permits.

Execution must use a copy of the bundle, never the repository fixture in place. Minimum sandbox properties: no network, no secrets in environment, clean working directory, controlled environment variables, resource limits, write access confined to a temporary output root, and no producer repository code on the execution path.

## Comparison contract

Comparison should proceed in layers:

1. Input closure digests before execution.
2. Per-row verifier raw outcome/status and diagnostics according to their schema stability classification.
3. Vacuity and retention artifact canonical bytes or canonical semantic payload.
4. Report rows, classifications, aggregation, and report digests.
5. Re-execution manifest digest and final report digest.

Exact byte equality is appropriate only for artifacts already specified as deterministic canonical bytes. If diagnostics embed absolute paths, line endings, timing data, or solver versions, the schema must explicitly label and normalize those fields. A mismatch in a stable field is `failed` once replay itself is decisive. A mismatch only in explicitly unstable fields is not verification unless the normalized semantic payload also agrees.

## Phased implementation plan

### Phase 0 — design acceptance (current)

Agree on lane separation, artifact gaps, replay modes, outcome vocabulary, and the #616 constraint. No implementation.

### Phase 1 — replay contract artifacts

Define a small producer/consumer contract for invocation, platform/runtime, input closure, output stability classification, and executor provenance. Decide how executor binary bytes are retained and referenced. This phase is schema/design work and can be rehearsed without executing real measurement.

### Phase 2 — consumer-owned synthetic replay harness

Implement the consumer orchestrator against synthetic fixtures and a mock verifier binary. Prove positive exact replay and negative mismatch detection: candidate mutation, report digest mutation, verifier outcome mismatch, missing binary, sandbox escape attempt, and unstable-field misuse. Register it as a separate unified lane only after the byte lanes remain independently green.

### Phase 3 — exact-binary historical replay assessment

Determine whether the round-1 pinned binary bytes are retained and can be fixtureized or otherwise supplied under digest verification. If yes, perform exact-binary replay in the consumer harness. If no, record round-1 exact replay as `missing_evidence`; do not substitute a rebuild and call it exact replay.

### Phase 4 — source-rebuild behavioral replay

Add a clean-environment source rebuild path keyed by `source_commit`, with explicit toolchain/platform recording. Compare behavior across at least two independent environments where practical. Report this as behavioral reproducibility, never exact executor authenticity.

### Phase 5 — certificate-aware validation

If proof certificates become available per row, add independent certificate validation. Prefer a consumer-owned certificate checker; otherwise use independently built verifier binaries and record the limited independence honestly.

### Phase 6 — reproducible build or attested build lane

Only as a separate work item, pursue reproducible builds, multi-builder digest attestations, or released checksummed binaries. That would reduce the #616 limitation for future rounds but cannot retroactively make round-1 reproducible from source.

## Recommended near-term decision

Do not block iteration-2 round-2 on the full re-execution lane. First add the replay metadata contract and preserve executor binary bytes for future rounds. For round-1, exact replay is possible only if the original binary bytes still exist; otherwise the honest state is permanent `missing_evidence` for exact-binary replay, while byte-level consumer verification remains valid within its narrower boundary.
