# Round7 byte-import closure consumer re-check

Date: 2026-12-06. Scope: chain-of-custody and byte-identity linkage evidence only; never correctness, measurement truth, approval, semantic equivalence, or outcome-quality evidence.

## Raw artifact digest pins

| artifact | sha256 | bytes |
|---|---|---:|
| producer import index | `fdfbcc4cc64843a259c222677dd691c74dc146452b0b30f6ddfa1e2055114e8f` | 248432 |
| byte import verification | `614c36adaa254b46d6ccae55bd32a166a3bee9f2dc01082c72fa5d3f30074505` | 18226 |
| naturalistic chain | `dc056e62333658fa59abc6aa81353742522fa0549fc25fd37e30fa34e02a52b4` | 215150 |
| protection chain | `2deef8b289b85cc22c7e7e0ce2dbe2e534c2c02ed86ea4300c7fb688aa5e16bd` | 106156 |

## Independent result

The consumer-created exact-merge-commit digest/git-blob index contains 650 producer-side round7 file entries: 403 naturalistic and 247 protection. 642 entries match pinned consumer-pilot bundle bytes exactly, including recomputed git blob ids. Eight producer-side root-level files have no byte source in that bundle: in each lane, `candidates_manifest.json` and `candidates_refusals.json` duplicate nested candidate files byte-for-byte, while `copy_tier_measurement.json` and `semantic_copy_measurement.json` are measurement metadata files absent from the source bundle.

The committed chain artifacts independently close generation-to-measurement linkage at candidate-digest granularity: naturalistic 58/58, protection 29/29. Event totals match the assembled rows/access entries (306 and 151). The only byte-level absent reference in each chain is the synthetic `round7-freeze-input-sha256:<digest>` marker; it is not an artifact file. `llm_request_id` remains a never-captured null-marker gap.

## Boundary

The chain artifacts are post-hoc additive normalization, not original capture. Byte-complete replay inputs do not establish a fresh exact-executor re-execution environment. The import index is consumer-created evidence at merge commit `1d00c8984297080b0b0bf63e65a2d6bb7bd64190`, not a producer-signed artifact.
