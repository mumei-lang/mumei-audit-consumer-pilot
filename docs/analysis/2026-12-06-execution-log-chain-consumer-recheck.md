# Execution-log chain assembly consumer re-check — 2026-12-06

Independent consumer re-verification of mumei-demo #761 execution-log chain assembly. The producer script was inspected as bytes but never executed; the consumer validator reimplements the assembly accounting directly from previously pinned vendored iteration-2 evidence.

## Boundary

Chain-of-custody linkage evidence only. This report does not claim original-capture truth, implementation correctness, measurement truth, approval, semantic equivalence, or outcome quality.

## Digest pins

| artifact | sha256 | bytes |
|---|---:|---:|
| `metrics/execution-log-chain-recheck/v0.json` | `d21ad1b988740a6e6183442a7a7b971bf29b66970fb193c2a606eed077aa634d` | 7943 |
| `evidence/execution-log-chain-recheck/PINNED_SOURCE.json` | `0b144c73bb0a3ccea024c3aac5cd9d706af6de12a2289f293fd407fdd3a24f8a` | 869 |
| producer assembly script (vendored) | `8fc8116dad54f7c883a293b40ab440a8e3379953572de30bf27354b7ba9a6bba` | 8144 |
| producer analysis doc (vendored) | `a42b1e83a7b97313624df0eb174a7cd05c52dd55d7c27f1f2d95636c3c5b9b0a` | 3090 |

## Independent recomputation

| lane | events | file-byte matches | absent file refs | mismatches | generation→measurement closure |
|---|---:|---:|---:|---:|---:|
| round4 | 176/176 | 242 | 0 | 0 | 28/28 |
| round5 | 161/161 | 221 | 0 | 0 | 27/27 |
| round6 | 161/161 | 221 | 0 | 0 | 31/31 |
| round7 naturalistic | 306/306 | 423 | 0 | 0 | 58/58 |
| round7 protection | 151/151 | 206 | 0 | 0 | 29/29 |

## Findings

- Producer-reported event totals and candidate-digest closure counts are independently supported for all five lane surfaces.
- Rounds 4-6 file-byte closure is independently supported: zero absent references and zero mismatches.
- Consumer material finding for round 7: although the producer assembly reports byte-level artifacts absent from the mumei-demo round directories, the corresponding prompt/draft/candidate and measurement-referenced file bytes are already present and pin-backed in the consumer-pilot vendored bundle. Independent recomputation verifies 423/423 file-reference digest matches for naturalistic and 206/206 for protection, with zero absent file references and zero mismatches.
- Each round-7 lane has one synthetic `round7-freeze-input-sha256:<digest>` measurement reference. It is a digest marker, not a path to a missing artifact file, and is counted separately rather than as byte absence.
- The numerical equality between producer-reported round-7 absent counts (423/206) and consumer-side match counts (423/206) is a scope coincidence, not evidence that the same byte population was available in the producer repository.
- LLM request/response identifiers were never captured at origin. Consumer reimplementation confirms that row artifact records carry no request-id fields; those fields remain unrecoverable rather than reconstructed.
- The producer did not commit the assembled chain JSON outputs. That absence does not block this consumer verification because the validator recomputes the linkage directly from pinned raw evidence, but it means the exact producer output bytes remain outside byte-level comparison.

## Verification status

Machine-checkable artifact outcome: `verified` for internal chain linkage and consumer-side byte availability. This is not a correctness or approval verdict.
