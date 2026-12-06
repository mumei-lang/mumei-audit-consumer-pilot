# Links `not_established` decomposition and execution-log completion design

Date: 2026-12-06. Scope: evidence-chain classification only; not correctness, measurement truth, approval, or outcome-quality evidence.

## Ten-link decomposition

| class | count | classification | rationale |
|---|---:|---|---|
| exact executor replay environment/sidecar absent | 5 | evidence missing, correctable | replay sidecar bytes, executor bytes, and digest-pinned invocation environment are concrete finite artifacts; absence prevents consumer re-execution but is not inherently impossible |
| generation-to-measurement execution-log chain absent | 5 | evidence missing, correctable | execution logs and explicit event-to-artifact join keys are finite producer artifacts; absence is incomplete capture, not a principled consumer limitation |

Neither class is justified as permanently `not_established` by design. Both are correctable evidence omissions. Until bytes exist, consumer non-closure remains correct.

## Producer feedback items

1. publish complete replay sidecar bytes and executor bytes for rounds 4–7, with digest-pinned invocation environment;
2. publish raw execution-log bytes linking generation events to measurement artifacts, including explicit event ids, artifact paths, digests, timestamps, and run identity;
3. never backfill by rewriting historical outputs; additive evidence must reference original artifact digests.

## Consumer completion machinery design

Add a future `execution-log-chain` evidence-join lane that validates: strict JSONL event structure, monotonic event ids within a run, exact artifact path/digest references, event-to-artifact coverage, and closure from generation request/response ids to measurement rows. Consumer validation must parse bytes independently and must not execute producer logging or measurement code. Missing events remain `not_established`; malformed or dangling references fail closed. This machinery can close the causal-chain class only after producer supplies the immutable logs.

## Digest-pin byte re-check result

`mumei-demo#744` / current main supplies five raw artifact sha256 pins. Consumer recomputation from vendored bytes matches 5/5 pins; no producer escalation is required. This closes the doc-to-artifact digest-binding gap for those artifacts only.
