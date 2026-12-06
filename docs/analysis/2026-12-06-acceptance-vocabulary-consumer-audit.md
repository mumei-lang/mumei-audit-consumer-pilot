# Acceptance vocabulary consumer-pilot audit

Date: 2026-12-06. This is a root-scoped machine audit of consumer-pilot `metrics/`, `evidence/`, and `profiles/`, plus a byte-pinned audit of the mumei-demo deterministic CI evidence-pack reference fixture. It is not semantic equivalence, correctness, adequacy, approval, measurement truth, operational success, or outcome-quality evidence.

## Scope rule

Only a root `outcome` field is treated as consumer acceptance vocabulary. Root `status`, `state`, `decision`, and `verdict` fields are inventoried as producer/process payload. Those payload/process statuses are not acceptance verdicts and must not be canonicalized merely because they share spelling with acceptance tokens. SARIF files are scanned as JSON because SARIF 2.1.0 is a JSON format; JSONL logs are not treated as single JSON documents.

Historical bytes are never rewritten. Twelve plain-text committed-draft files under the multi-round measurement fixture are intentionally non-JSON input fixtures and are counted separately rather than treated as malformed machine artifacts.

## Consumer-pilot result

| class | count |
|---|---:|
| JSON/SARIF files scanned | 1689 |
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

## v0.7.3 release-artifact surface

The Linux GNU release asset `mumei-x86_64-unknown-linux-gnu.tar.gz` is pinned by the published asset digest `5461fdce61506623fcfd10d9af0a9f08092684642d4b006dec699c1b03ad3419` (37300903 bytes). Its 68 JSON machine-readable members are vendored byte-for-byte under `evidence/release-artifact-v0.7.3/extracted-json/`; the large binary and `.mm` sources are not vendored because they are not JSON acceptance-vocabulary surfaces.

Audit result: 68 pinned JSON files, zero root `outcome` fields, zero unclassified root outcomes, and 1428 recursive payload/process `status` entries. Token counts include `satisfiable` 706, `verified` 700, `unknown` 6, `unknown_fragment` 6, `skipped` 6, and literal `status` 4. These are proof/cache evidence data, not consumer acceptance verdicts or release approval.

The release artifact therefore structurally preserves the acceptance/payload separation for its machine-readable JSON members. The consumer-side correction is that these statuses are inventoried without promotion into acceptance vocabulary; historical bytes are not rewritten.

## Digest pins

| artifact | sha256 | bytes |
|---|---|---:|
| `metrics/acceptance-vocabulary-audit/v0.json` | `a0034beaa3986e5d773a7c1de43cb07cd21628ac613ba5fe2ce5ee2f15bf6f2f` | 102977 |
| `profiles/acceptance-vocabulary-taxonomy/v0.json` | `7bb3aa00650bbf11921f50b378fffb7974fe9c044163a879bb3a7b26f03d8b1a` | 1700 |
| `evidence/demo-evidence-pack/v0/PINNED_SOURCE.json` | `c819e6aef9d7d1876f89c231d97e53b9ecaf7224880117a8755f9a58f12a4360` | 5319 |
| `evidence/release-artifact-v0.7.3/PINNED_SOURCE.json` | `3ab2cb27595bbd04199a8e57f9f6678ec30b934a6e5ddafae46c52868ae48a9a` | 16560 |
| `scripts/validate_acceptance_vocabulary_audit.py` | `80b94934bc34d2c70164ce746e8815165d2626cfd9e31952d6f86687072e608d` | 14594 |
