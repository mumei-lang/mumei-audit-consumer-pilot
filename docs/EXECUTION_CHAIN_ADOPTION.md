# Execution chain adoption in the pilot consumer

This document records how the pilot consumes mumei execution-chain evidence and the distribution friction found while wiring it. It is operational documentation, not a proof of correctness claim.

## What is wired

The audit workflow verifies execution-chain evidence with an **independent consumer-side checker** — a different implementation from the producer's own `mumei execution-log verify-chain`. Producer self-testimony never substitutes for consumer verification; the two agree byte-for-byte on chain digest computation only because both implement the same published format contract.

Flow per audit run:

1. The composite action's internal `mumei verify` invocations append hash-chained entries to `execution-log.jsonl` under `.mumei/` relative to each verify invocation's working directory.
2. The audit job stages the log (workspace search, since the action does not expose the verify working directory) into the `mumei-execution-chain` artifact.
3. The verify-downloaded-evidence job downloads it, fetches `check_execution_chain.py` from mumei-demo at a pinned full-commit ref, and verifies chain consistency — broken links, reordered entries, or tampered fields fail closed.
4. Head pinning: if `.mumei/execution-chain-head.json` is committed, the presented chain must either match the pin exactly or extend it. Anything else is truncation, rollback, or regeneration evidence and fails. First adoption records the current head without failing.

## Operational notes

- Absence of a log is valid (an audit with zero verify invocations produces none); presence must verify.
- Per-run chains are intra-run evidence. Cross-run continuity (this run extends the last accepted head) requires a persistent lane such as the mumei-demo weekly execution-chain lane; a pull-request-triggered audit starts each run in a fresh workspace and cannot provide it by itself.
- Witnessless limit: a chain verifies its own internal consistency only. Wholesale regeneration — an attacker discarding the real history and writing a self-consistent replacement — is not detectable without an external reference such as the committed pin or a continuity ledger. The pin check is the zero-cost mitigation; it does not cover an attacker who can rewrite both the log and the pin, which remains out of scope (Phase B/C territory in the upstream roadmap).

## Measured adoption state (this PR's CI run)

The wiring ran in this pull request's CI and behaved correctly in both jobs, but the audit produced **no execution log**: the pilot pins `mumei-version: v0.7.1`, a release that predates the upstream execution-log feature (mumei#1563, currently on develop only). Absence is handled as designed — valid, never silent — but end-to-end chain evidence in the pilot's own CI is blocked on a mumei release that includes the feature. The consumer verification path itself is proven: a real `mumei verify` with the current develop binary produces a chained log, and the exact pinned-ref checker fetched the same way as in CI verifies it as consistent (locally reproduced with the checker at this PR's pin). Once a release including mumei#1563 is cut and the pilot's `mumei-version` pin moves forward, the wiring requires no changes — presence must verify, and it will.

## Distribution friction found (honest record)

1. **Execution-log availability is version-gated with no consumer-visible signal.** A consumer pinning a stable mumei release cannot tell from the action contract whether chain evidence will be produced at all. Improvement proposal: the action should surface `execution_log_entries` as a step output so consumers can distinguish "feature absent" from "zero verifies".
2. **Log location is not part of the action contract.** mumei writes the log relative to each verify invocation's working directory, and the composite action does not expose where verification runs. The consumer must search the workspace. Improvement proposal: the action should stage the log into the evidence artifact itself, or document the output path as a step output.
3. **The consumer checker has no packaged distribution.** It is fetched as a single file from mumei-demo at a pinned commit — the same pattern as the artifact verifier — which works but makes versioning informal. Improvement proposal: publish the checker with the mumei-agent action or as a versioned artifact so the pin can move in lockstep with the action ref.
4. **No cross-repo version skew check.** The chain format version (`mumei.execution-log-entry/v1`) is embedded in entries, so a format change is detectable at verification time rather than silent — this part is well-designed.

## References

- Format and consumer verification contract: [EXECUTION_CHAIN_CONSUMER_SPEC.md in mumei-demo](https://github.com/mumei-lang/mumei-demo/blob/main/docs/EXECUTION_CHAIN_CONSUMER_SPEC.md)
- Continuous-lane operation with continuity gating: [EXECUTION_CHAIN_LANE_RUNBOOK.md in mumei-demo](https://github.com/mumei-lang/mumei-demo/blob/main/docs/EXECUTION_CHAIN_LANE_RUNBOOK.md)
