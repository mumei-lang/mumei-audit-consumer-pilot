# Acceptance vocabulary consumer-pilot audit

Date: 2026-12-06. This is a root-scoped machine audit of consumer-pilot `metrics/`, `evidence/`, and `profiles/`. It is not semantic equivalence, correctness, adequacy, approval, measurement truth, operational success, or outcome-quality evidence.

## Scope rule

Only a root `outcome` field is treated as consumer acceptance vocabulary. Root `status`, `state`, `decision`, and `verdict` fields are inventoried as producer/process payload. Those payload/process statuses are not acceptance verdicts and must not be canonicalized merely because they share spelling with acceptance tokens.

Historical bytes are never rewritten. Twelve plain-text committed-draft files under the multi-round measurement fixture are intentionally non-JSON input fixtures and are counted separately rather than treated as malformed machine artifacts.

## Result

| class | count |
|---|---:|
| JSON files scanned | 1603 |
| files with root vocabulary | 203 |
| canonical root acceptance outcomes | 86 |
| acceptance aliases | 0 |
| legacy domain outcomes | 3 |
| unclassified root outcomes | 0 |
| payload/process entries inventoried | 124 |
| intentional non-JSON fixture files | 12 |

Root acceptance outcomes are `verified` 79, `not_established` 5, `aligned` 1, and `diverged` 1. The three legacy domain outcomes are `compatibility_reconstructed` 2 and `partial_rehearsal_gaps_present` 1; they are retained as historical domain vocabulary, not acceptance verdicts.

## Correction embodied in the taxonomy profile

The audit introduces `profiles/acceptance-vocabulary-taxonomy/v0.json` to correct the scope confusion in a purely additive way: process tokens such as `success`, `completed`, and `failed`, decision tokens such as `accept`/`defer`, and proof or migration verdicts are payload vocabulary, not consumer acceptance vocabulary. Existing historical artifacts are not rewritten.

## External surfaces

The mumei-demo generated evidence pack and the release artifact are `not_established` in this audit surface until their exact machine-readable bytes are vendored with versioned producer pins. This is a scope boundary, not a claim that those surfaces are absent or incorrect.
