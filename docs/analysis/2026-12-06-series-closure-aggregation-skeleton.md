# Series closure aggregation skeleton

Date: 2026-12-06. Scope: skeleton for the final consumer-side aggregation across measurement rounds 4–7, Machine-TV, contract benchmark, and golden-path evidence. This is an evidence inventory framework only; it is not correctness, measurement truth, approval, release readiness, semantic equivalence, or outcome-quality evidence.

## Fixed source pins

| aggregate input | current sha256 |
|---|---|
| evidence join longitudinal matrix | `0b5678da2abb7dab497e72407f62627023abd3dcb42fb7fb189bd5c600c025b6` |
| consumer trust report | `c8e3c64e0cb9414a864bb28219bbe0a0083a9d457f193397af9fdfd814c14749` |
| llm-contract remeasurement re-check | `62de8a24b77ad2347c48928ee3f1442532106301c21e2336219c2e2587b120eb` |
| benchmark baseline precheck | `626e7c61e9a7c35596e5b1a5338efc01db2fe61c1d6d327641d68e1508104bfb` |
| v0.7.4 tag-decision evidence index | `28796dcceae2eb4417c4e1f8c93ac0dd05e9904b6f00a9b5507ffb5daee71ecb` |

## Evidence-join inventory

| evidence join | edges | established | unresolved | blocking unresolved |
|---|---:|---:|---:|---:|
| round4-real-v0 | 6 | 6 | 2 | 2 |
| round5-real-v0 | 6 | 6 | 2 | 2 |
| round6-real-v0 | 4 | 4 | 2 | 2 |
| round7-protection-real-v0 | 8 | 8 | 2 | 2 |
| round7-naturalistic-real-v0 | 10 | 10 | 2 | 2 |
| machine-tv-instruction-stream-v0 | 1 | 1 | 0 | 0 |
| machine-tv-instruction-stream-mul-v0 | 1 | 1 | 0 | 0 |
| machine-tv-instruction-stream-max-v0 | 1 | 1 | 0 | 0 |
| machine-tv-instruction-stream-load-v0 | 1 | 1 | 0 | 0 |

Current trust-report inventory: 38 independent-recomputation edges, 0 producer-declaration edges, 0 edge-level `not_established`, and 10 blocking links `not_established` across the target scope. The absence of producer-declaration edges means only that the current classified edge vocabulary did not place entries in that bucket; it is not a completeness or quality claim.

## Independently recomputed versus producer-declared

| area | consumer status in current corpus | residual boundary |
|---|---|---|
| rounds 4–7 evidence joins | structural digests and join rows independently recomputed | executor replay environment and execution-log chain absent |
| Machine-TV instruction streams | byte-window reconstruction, artifact shape, and object digest recomputation established for pilot-add/mul/max/load | translation correctness and semantic equivalence out of scope |
| llm-contract remeasurement | raw-row aggregation independently recomputed: current `[4,4,3]`, baseline `[5,4,4]` | `--check 0 problems` not independently executed; original analysis-doc digest pin absent in #308 vendored bytes |
| benchmark baseline | recorded values `12/171`, `211`, `[5,4,4]` consistency-checked against vendored bytes | full specimen corpus immutability not established |
| golden path / migration readiness | wholesale rederivation pass after additive schema evolution | does not imply migration correctness or production adequacy |

## Known unresolved-link classes

The 10 blocking unresolved links collapse into two recurring classes:

1. exact executor replay cannot be re-executed because replay sidecar bytes, executor bytes, or digest-pinned invocation environments are absent;
2. generation-to-measurement causality lacks execution-log bytes with explicit event-to-artifact join keys.

Closure requires producer-supplied immutable bytes for those classes or an explicit consumer decision to keep them permanently outside the verified chain. No silent closure is allowed.

## Final aggregation outline

The final report should contain, without scalar scoring:

1. source-pin table with repository, commit, path, sha256, byte count, and git blob sha;
2. per-round independent-recomputation inventory;
3. residual `not_established` inventory grouped by missing evidence class;
4. producer-declared facts explicitly separated from consumer-recomputed facts;
5. versioned artifact evolution notes, including additive schema evolution and remeasurement replacement;
6. explicit non-claims: correctness, statistical significance, lane reliability, productivity, approval, semantic equivalence, and outcome quality.
