# Machine-TV / Lean readiness evidence consumer recheck

Date: 2026-12-06
Status: v0.7.4 readiness evidence availability audit; no implementation/proof correctness verdict.

## Scope and method

The consumer vendored 18 merged producer patch byte streams (14 `mumei`, 4 `mumei-lean`) and 7 producer analysis documents. It recomputed every patch SHA-256, byte count and Git blob SHA from bytes copied out of the merged producer repositories, then pinned those vendored bytes in `evidence/readiness-evidence-recheck/patch-index.json` and `CONSUMER_PINLIST.sha256`. The validator re-verifies byte identity without executing or importing producer implementation code.

## Independent result

| Surface | Result |
| --- | --- |
| Machine-TV merged patch evidence | 14/14 vendored patch digests match |
| Lean merged patch evidence | 4/4 vendored patch digests match |
| Machine-TV array-memory documented patch pins | 5/5 documented pins match independently recomputed patch bytes |
| Machine-TV symbolic/decode outcomes | `not_established`: raw test logs, objdump/llvm-objdump logs, llvm-mc logs and replay output bytes are not durably vendored |
| Machine-TV admission decision | not established as measurement truth; the producer document frames no-go as an evidence/design decision, not proof correctness |
| Lean std unknown scan | `not_established`: certificates, scan output, solver logs and escalation bundle bytes are absent, so 59/356/350/3 cannot be independently recomputed |
| Lean axiom-audit behavior | `not_established`: patch bytes are pinned, but raw live Lean audit output bytes are absent |

## Interpretation boundary

This recheck establishes patch/document byte identity and evidence availability only. It does not establish implementation correctness, proof correctness, semantic equivalence, admission adequacy, approval, productivity or outcome quality. The patch digest pins follow `patch_digest_input = git diff --binary --full-index <merge>^1 <merge>`; exact merge commits and hashes are machine-pinned in `metrics/readiness-evidence-recheck/v0.json`.

## Required producer evidence

For semantic or scan claims to become byte-reproducible, producers must publish durable digest-pinned bytes for the raw artifacts listed in `metrics/readiness-evidence-recheck/v0.json`, or explicitly mark those claims non-byte-reproducible.
