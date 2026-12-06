# Acceptance vocabulary consumer-pilot audit

Date: 2026-12-06. This is a root-scoped machine audit of consumer-pilot `metrics/`, `evidence/`, and `profiles/`, plus a byte-pinned audit of the mumei-demo deterministic CI evidence-pack reference fixture. It is not semantic equivalence, correctness, adequacy, approval, measurement truth, operational success, or outcome-quality evidence.

## Scope rule

Only a root `outcome` field is treated as consumer acceptance vocabulary. Root `status`, `state`, `decision`, and `verdict` fields are inventoried as producer/process payload. Those payload/process statuses are not acceptance verdicts and must not be canonicalized merely because they share spelling with acceptance tokens. SARIF files are scanned as JSON because SARIF 2.1.0 is a JSON format; JSONL logs are not treated as single JSON documents.

Historical bytes are never rewritten. Twelve plain-text committed-draft files under the multi-round measurement fixture are intentionally non-JSON input fixtures and are counted separately rather than treated as malformed machine artifacts.

## Consumer-pilot result

| class | count |
|---|---:|
| JSON/SARIF files scanned | 1620 |
| files with root vocabulary | 204 |
| canonical root acceptance outcomes | 86 |
| acceptance aliases | 0 |
| legacy domain outcomes | 3 |
| unclassified root outcomes | 0 |
| payload/process entries inventoried | 125 |
| intentional non-JSON fixture files | 12 |

Root acceptance outcomes are `verified` 79, `not_established` 5, `aligned` 1, and `diverged` 1. The three legacy domain outcomes are `compatibility_reconstructed` 2 and `partial_rehearsal_gaps_present` 1; they are retained as historical domain vocabulary, not acceptance verdicts.

## Correction embodied in the taxonomy profile

The audit introduces `profiles/acceptance-vocabulary-taxonomy/v0.json` to correct the scope confusion in a purely additive way: process tokens such as `success`, `completed`, and `failed`, decision tokens such as `accept`/`defer`, and proof or migration verdicts are payload vocabulary, not consumer acceptance vocabulary. Existing historical artifacts are not rewritten.

## mumei-demo evidence-pack surface

The exact generated reference-fixture pack is vendored byte-for-byte under `evidence/demo-evidence-pack/v0/pack/` with `PINNED_SOURCE.json` recording all 23 file digests and the generation commits. The pack was generated in deterministic fixture mode from:

- `mumei-demo` `f86b119bf7e24ee25b4aa2267073a0436df83ca1`
- `mumei` `fb5b4652fe9f80d6159bcbdb1fe71e654f8c31b3`
- `mumei-agent` `3aae5c059e071ebd8c5683e19e7880d284524067`

This is a consumer-generated reference fixture observation, not a producer-published release outcome. The generated pack manifest itself does not carry those repository pins; the consumer pin supplies that provenance externally.

Audit result for the vendored pack:

| class | count/result |
|---|---:|
| pinned files | 23 |
| JSON/SARIF files scanned | 14 |
| root acceptance outcomes | 0 |
| unclassified root outcomes | 0 |
| recursive payload/process entries | 27 |
| canonical JSON/SARIF files | 8 |
| generated-companion JSON/SARIF files | 5 |
| incidental JSON files | 1 |

No file in the pack has a root `outcome`; therefore the pack does not structurally present a consumer acceptance verdict. Recursive inventory does find payload/process tokens including `verified` 3, `refuted` 3, `success` 2, `satisfiable` 2, `accepted` 1, `ready_for_human_review` 1, and `verification_passed` 1. The SARIF `accepted` token is a suppression state, not the release acceptance decision `accept`. Under the taxonomy these remain evidence data or process state, never consumer acceptance verdicts.

The eight canonical JSON/SARIF artifacts are `audit.json`, `audit.sarif`, `audit-baseline.json`, `migration_plan.json`, `migration_execution.json`, `verification.json`, `reference.proof.json`, and `manifest.json`. Five generated-companion JSON/SARIF files sit under the migration-execution generated directory. `execution-chain-head.json` is present in the pack directory but absent from the manifest's canonical `artifact_paths`, so the consumer classifies it as incidental rather than canonical evidence. That classification is a boundary correction on the consumer side; it does not rewrite producer bytes.

The release artifact remains `not_established` in this audit surface until its exact machine-readable acceptance surface is vendored with a versioned pin. This is a scope boundary, not a claim that the surface is absent or incorrect.

## Digest pins

| artifact | sha256 | bytes |
|---|---|---:|
| `metrics/acceptance-vocabulary-audit/v0.json` | `09de84407404ea72630e619e691c6b7cc4e86d8b3aa6ce721ba27a6bd507dd05` | 98672 |
| `profiles/acceptance-vocabulary-taxonomy/v0.json` | `7bb3aa00650bbf11921f50b378fffb7974fe9c044163a879bb3a7b26f03d8b1a` | 1700 |
| `evidence/demo-evidence-pack/v0/PINNED_SOURCE.json` | `c819e6aef9d7d1876f89c231d97e53b9ecaf7224880117a8755f9a58f12a4360` | 5319 |
| `scripts/validate_acceptance_vocabulary_audit.py` | `b81bb02e4bf46b1ea7d5738b8fb4e86030779b23445335f44662dff7cc09d8e9` | 10347 |
