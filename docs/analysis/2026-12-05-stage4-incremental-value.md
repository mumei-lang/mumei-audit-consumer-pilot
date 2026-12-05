# Stage 4 executor-dependent replay — incremental value assessment

Date: 2026-12-05
Status: consumer analysis; no correctness, adequacy, approval, detection, resolution, separation, verifier-correctness, build-provenance, or semantic-equivalence claim

## Question

After round-3 exact transcript replay and stage-2/3 deterministic replay, what incremental value remains for the originally planned stage 4 executor-dependent recomputation?

## What is already established independently

For round-3, the consumer evidence already separates these facts:

1. Exact replay of the 26 measured rendered inputs under the pinned executor/runtime closure reproduced the recorded normalized verifier transcripts exactly. This was fresh executor execution, not mere comparison of stored JSON text.
2. Stage-1 decision-table replay independently recomputed report classifications from transcript positions and evaluator-artifact verdicts for 26/26 rows.
3. Stage-2 deterministic row-field replay independently recomputed substitution, substitution invariance, rendered digests, control-spec digests, and baseline witness retention. Round-3 raw vacuity control witness values remain absent, so direct vacuity replay is still `missing_evidence`.
4. Stage-3 deterministic composed-artifact replay reconstructed all 26 report rows, all four report byte serializations, and the 107-entry measurement access log exactly.

These facts are narrow mechanical replay evidence only. They do not establish verifier correctness, measurement correctness/adequacy, live defect detection, resolution, separation, semantic equivalence, actor authenticity, or build provenance.

## Original stage-4 scope versus exact replay

The design document originally scoped stage 4 as:

- vacuity control-spec verification/witness extraction;
- rendered buggy verification;
- rendered fixed verification;
- comparison of normalized raw transcript objects and evaluator artifacts.

For rendered buggy/fixed verification, this is largely the same epistemic operation as the already completed exact replay: execute the pinned binary on digest-pinned rendered inputs under the pinned runtime and compare normalized transcript objects. Repeating it under the same single platform/loader closure would add little new information. It would be another run of the same test, not a new evidence class.

## Remaining incremental value

Stage 4 still has narrow incremental value in exactly four areas:

1. **Vacuity control execution closure** — the largest gap. Round-3 lacks raw control verifier output/witness values for the control spec. A stage-4 increment that executes the reconstructed control spec and compares normalized requires-witness output would close the current `missing_evidence` component. Without that output surface, deterministic stage 2 cannot independently replay the witness.
2. **End-to-end composition check** — stage 4 can connect independently reconstructed rendered bytes to fresh executor output in one invocation chain, reducing the number of separately trusted handoff assumptions. This is incremental but modest because exact replay already executed those rendered bytes freshly.
3. **Runtime/environment sensitivity matrix** — rerunning under deliberately varied platforms, loader configurations, or resource limits could test whether the pinned transcript is stable. That would be new evidence about environmental sensitivity, but still not correctness evidence. It is optional hardening rather than a prerequisite for semantic measurement replay.
4. **Negative-control executor lanes** — mutated inputs or mutated invocation contracts can verify that the harness actually fails closed rather than accidentally matching stale transcripts. These are implementation tests, not measurement evidence.

## Honest conclusion

A broad stage-4 implementation is **not necessary as currently framed** for buggy/fixed transcript generation: exact replay already performs the executor-dependent portion. Implementing a duplicate broad stage 4 would mostly rename evidence already collected.

A narrow stage-4 increment is still valuable if re-scoped to:

1. supply or freshly generate raw vacuity control verifier output including requires-witness values;
2. independently replay those witness values in the consumer bounded evaluator;
3. record loader/environment mutations as explicit negative or sensitivity tests;
4. keep executor provenance and output stability as producer declarations unless independently established.

The absence of this narrow increment should remain `missing_evidence`, not a defect inference and not evidence against the measurement outcome.

## Minimum input closure for the narrowed increment

- digest-pinned candidate bytes;
- digest-pinned port bytes;
- consumer-reconstructed control-spec bytes and their digest;
- pinned executor/runtime bytes and invocation contract;
- raw control verifier stdout/stderr or normalized JSON object, including requires-witness values and provenance metadata;
- explicit platform/loader record;
- artifact serialization contract for any newly persisted control artifact.

If the executor is freshly run instead of using supplied control output, the raw output must still be persisted or content-addressed; otherwise later consumers cannot distinguish replay computation from producer transcription.

## Recommendation

Do not implement broad duplicate stage 4. Implement a narrow **vacuity-control replay closure** lane when producer supplies the missing control witness bytes or when the consumer CI/runtime lane is explicitly authorized to execute pinned binaries. Treat additional environment-matrix replay as optional hardening, not required closure.
