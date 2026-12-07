# Acceptance vocabulary unified consumer audit — post-T7-sixth snapshot

Date: 2026-12-07
Status: current additive audit snapshot; historical artifacts and the 2026-12-06 audit document are not rewritten

## Boundary

This document inventories acceptance vocabulary separation across the consumer-pilot root scan, the byte-pinned mumei-demo deterministic CI evidence-pack reference fixture, and the byte-pinned v0.7.3 Linux GNU release-artifact JSON surface. It is not semantic equivalence, correctness, adequacy, approval, measurement truth, operational success, lane reliability, or outcome-quality evidence.

Only a root `outcome` field is treated as consumer acceptance vocabulary. Root or nested `status`, `state`, `decision`, `verdict`, and domain payload keys are evidence/process data, not consumer acceptance verdicts. Historical bytes are never rewritten; corrections are additive taxonomy or documentation records.

## Consumer-pilot root scan

Current committed audit artifact: `metrics/acceptance-vocabulary-audit/v0.json` after the T7 sixth evidence merge.

| class | count |
|---|---:|
| JSON/SARIF files scanned | 2110 |
| files with root vocabulary | 230 |
| canonical root acceptance outcomes | 96 |
| acceptance aliases | 0 |
| legacy domain outcomes | 3 |
| unclassified root outcomes | 0 |
| payload/process entries inventoried | 141 |
| intentional non-JSON fixture files | 12 |

Root acceptance outcome token counts are `verified` 89, `not_established` 5, `aligned` 1, and `diverged` 1. Legacy domain outcome tokens remain `compatibility_reconstructed` 2 and `partial_rehearsal_gaps_present` 1; they are historical domain vocabulary, not consumer acceptance verdicts.

Top-level payload/process token counts are `pending_human_decision` 55, `success` 19, `completed` 14, `applied_to_copy` 10, `retained` 9, `nonempty_witness_replayed` 9, `measured` 7, `accept` 7, `emitted_by_audit_cli` 5, `validated` 2, `defer` 2, `narrow_domain` 1, and `verified` 1. Payload key counts are `status` 58, `state` 55, `verdict` 18, and `decision` 10. These rows remain payload/process inventory only.

The validator recomputed the complete audit independently and returned `verified` with no problems. Since aliases and unclassified root outcomes are both zero, no additional vocabulary correction is required in this snapshot. The existing taxonomy profile remains the additive correction that prevents process tokens such as `success`, `completed`, `failed`, `accept`, `defer`, proof statuses, and migration verdicts from being promoted into consumer acceptance vocabulary.

## mumei-demo evidence-pack surface

The vendored byte-for-byte deterministic reference fixture remains bound by `evidence/demo-evidence-pack/v0/PINNED_SOURCE.json`.

| class | count/result |
|---|---:|
| surface binding status | established |
| pinned files | 23 |
| JSON/SARIF files scanned | 14 |
| canonical JSON/SARIF files | 8 |
| generated-companion JSON/SARIF files | 5 |
| incidental JSON files | 1 |
| root acceptance outcomes | 0 |
| unclassified root outcomes | 0 |
| recursive payload/process entries | 27 |

No file in the pack has a root `outcome`; therefore the pack does not structurally present a consumer acceptance verdict. Recursive payload/process token counts are `present` 5, `refuted` 3, `verified` 3, `emitted_by_audit_cli` 3, `absent` 2, `satisfiable` 2, `success` 2, `accepted` 1, `full` 1, `not_available` 1, `not_bound_to_generated_mm` 1, `ready_for_human_review` 1, `skipped_no_change` 1, and `verification_passed` 1. The SARIF `accepted` token is a suppression state, not the release acceptance decision `accept`.

The canonical JSON/SARIF artifacts remain `audit.json`, `audit.sarif`, `audit-baseline.json`, `migration_plan.json`, `migration_execution.json`, `verification.json`, `reference.proof.json`, and `manifest.json`. `execution-chain-head.json` remains incidental because it is absent from the manifest's canonical `artifact_paths`; this is a consumer-side boundary classification and does not rewrite producer bytes.

## v0.7.3 release-artifact surface

The Linux GNU release asset remains pinned as `mumei-x86_64-unknown-linux-gnu.tar.gz` sha256 `5461fdce61506623fcfd10d9af0a9f08092684642d4b006dec699c1b03ad3419` (37300903 bytes). Its vendored JSON machine-readable members remain byte-for-byte under `evidence/release-artifact-v0.7.3/extracted-json/`.

| class | count/result |
|---|---:|
| surface binding status | established |
| pinned JSON files | 68 |
| root acceptance outcomes | 0 |
| unclassified root outcomes | 0 |
| recursive payload/process entries | 1428 |

Recursive payload/process token counts are `satisfiable` 706, `verified` 700, `unknown` 6, `unknown_fragment` 6, `skipped` 6, and literal `status` 4, all under key `status`. These are proof/cache evidence data, not consumer acceptance verdicts or release approval. The release artifact therefore structurally preserves the acceptance/payload separation for its machine-readable JSON members.

## Unified audit conclusion

Across all three surfaces, the current machine audit found zero unclassified root outcomes and zero root acceptance outcomes in the two external evidence surfaces. The unified vocabulary correction is therefore already embodied in the taxonomy and current audit artifact: no historical byte rewrite is needed or permitted, and no payload/process token is promoted into an acceptance verdict.

## Digest pins

| artifact | sha256 | bytes |
|---|---:|---:|
| `metrics/acceptance-vocabulary-audit/v0.json` | `6db2a23e39227a492d110f3011f7e9cb062eaca6d35cc39cf2c2c4744c75649b` | 85166 |
| `profiles/acceptance-vocabulary-taxonomy/v0.json` | `7bb3aa00650bbf11921f50b378fffb7974fe9c044163a879bb3a7b26f03d8b1a` | 1700 |
| `evidence/demo-evidence-pack/v0/PINNED_SOURCE.json` | `c819e6aef9d7d1876f89c231d97e53b9ecaf7224880117a8755f9a58f12a4360` | 5319 |
| `evidence/release-artifact-v0.7.3/PINNED_SOURCE.json` | `3ab2cb27595bbd04199a8e57f9f6678ec30b934a6e5ddafae46c52868ae48a9a` | 16560 |
| `scripts/validate_acceptance_vocabulary_audit.py` | `4a5ff83aae7acdc6583aeadc1a0ae121c582e3d16c9d4fea1f873d3359613bbe` | 14813 |
| `tests/test_acceptance_vocabulary_audit.py` | `7c0c32714ee98f86240fe5e7f06c2626d8ba5cc42e8f86eda600faf4a1521523` | 9701 |
