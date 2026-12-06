# Series closure final integration

Date: 2026-12-06. Scope: final consumer-side integration after the last merged measurement evidence. This document inventories independent consumer rechecks, separates producer-reported/not-established items, and records remaining gaps. It is not correctness, measurement truth, approval, release readiness, statistical significance, semantic equivalence, productivity, or outcome-quality evidence.

## Closure inputs and digest pins

| input | sha256 | bytes |
|---|---|---:|
| `metrics/consumer-trust-report/v1.json` | `5f2a8d4ffdb0a3c217712779c6d79f1bfbac6c0af23041e709847e7dbb799cc4` | 33790 |
| `metrics/lane-c-round4-recheck/v0.json` | `75cf631eedba8c00820a867afd2c80098e4871466070695f284adedbcf2f0c7c` | 13253 |
| `metrics/prompt-round2-recheck/v0.json` | `d4e438752b803d5ccab74ade621aaccc60f0c8a7201c5383a843cada575e5fd8` | 11536 |
| `metrics/sequence-subclass-recheck/v0.json` | `b192c92a084f4deeabc5336b5ef394765def57e2d7068f577631a65f7d8ea2bf` | 2937 |
| `docs/analysis/2026-12-06-links-not-established-final-state.md` | `b13cf08fe501cb2225fcbaf1eb60f99b4fa33e30ee9425a4e57252f9f13d9715` | 2144 |

## Final measurement additions

- Lane C round 4 (#356): manifest 160/160 exact; 21/21 first-attempt completions; 37/37 LLM-call reports; R recomputed 45/176→43/176; preflight HTTP 200 remains producer-reported because only a status code is recorded.
- Prompt round 2 (#357): all 10 artifact pins exact; A false acceptance `[1,3,3,2,2]` mean 2.2, B `[2,2,0,1,2]` mean 1.4, paired mean 0.8, bootstrap `[-0.4,2.0]`, guardrail regression `-2.0`; no fa-reduction claim is supported by the pre-registered interval.
- Sequence-subclass remeasurement (#358): internal manifest 50/50 exact; dateutil 337→332 with removed coverage fingerprints 5, added 0, verification-status transitions 0; other four repos unchanged.

## Consumer recheck inventory

The final corpus contains these independent consumer recheck/precheck lanes:

`antecedent-correction`, `antecedent-exclusion`, `antecedent-vacuity`, `audit-lane-ux`, `benchmark-baseline-precheck`, `callee-precondition`, `callee-supersession`, `encoding-risk`, `exception-join`, `execution-log-chain`, `fa-correction`, `fresh-consumer`, `fresh-distinctness`, `human-lane-wiring`, `lane-c-llm-remeasurement`, `lane-c-round2`, `lane-c-round3-void`, `lane-c-round4-prereg`, `lane-c-round4`, `lane-c-runner-log`, `lean-live-replay`, `lean-phase4-scan`, `lean-unknown-taxonomy`, `llm-contract-remeasurement`, `machine-tv-clippy-regenerated`, `machine-tv-evidence`, `machine-tv-extended`, `noise-byte-recompute`, `noise-remeasurement`, `prompt-round2`, `prompt-strengthening`, `provider-fail-closed`, `readiness-evidence`, `receiver-alias`, `replay-sidecar`, `round7-byte-import`, `sequence-subclass`, `type-constructor`, `write-trace`.

Each lane boundary remains byte/row/schema/document recomputation only unless its own validated artifact states otherwise. None is evidence of implementation correctness, semantic equivalence, adequacy, defect absence, lane reliability, productivity, approval, or outcome quality.

## Producer-reported or not-established items explicitly retained

| area | final consumer status |
|---|---|
| Lane C round4 provider preflight HTTP 200 | producer-reported, not independently byte-established |
| prompt round2 provider probe HTTP 200 | producer-reported, not independently byte-established |
| prompt round2 antecedent-vacuity survival | producer-reported, not independently byte-established; mutation rows/per-operator outputs absent |
| Lane C LLM remeasurement retry accounting | not independently established; runner retry/invocation logs absent |
| original evidence-surviving mean correction input | not established; original input artifact bytes were unpinned/overwritten |
| provider fail-closed behavior in #1684 | not independently established; patch bytes pinned but raw behavioral output absent |
| early noise remeasurement inventory | not established where raw before/after audit bytes were unavailable; later receiver/exception/fresh-distinctness/sequence-subclass archives close only their own byte rows |
| readiness Lean scan/axiom behavior | not independently established where live scan/certificates/logs are absent |
| Machine-TV symbolic/decode outcome behavior | not independently established where raw logs/replay outputs are absent |
| mutation operator implementation correctness | not established; consumer validates rows/bytes without executing or trusting producer mutation machinery |
| planted-defect precheck status | `not_established` in the baseline precheck artifact |

## Remaining evidence-link gaps

The original 10 blocking links finish as:

- execution-log causal chain: 5/5 resolved only at post-hoc chain-linkage level;
- exact-executor replay environment: 5/5 still open.

Thus total current blocking gaps are 5. `llm_request_id` was never captured and is unrecoverable. Exact executor re-execution is still not established because complete replay sidecar bytes, executor bytes, and digest-pinned invocation environments are absent. No link is fully closed without residual boundary.

## Closure statement

All measurement series assigned to this consumer lane are now closed as evidence-inventory lanes. Closure means the available producer evidence has been inventoried and independently byte/row-rechecked where possible, with unresolved evidence gaps explicitly retained. It does not mean the underlying measurements are correct, adequate, significant, complete, semantically valid, productive, or release-approved.
