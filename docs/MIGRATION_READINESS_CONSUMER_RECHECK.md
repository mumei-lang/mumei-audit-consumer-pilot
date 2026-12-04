# Migration readiness consumer re-check (consumer-pilot#95)

`scripts/recheck_migration_readiness.py` independently re-validates the
easter3 and ymd2ord migration readiness packaging vendored byte-for-byte
under `evidence/migration-readiness/` from mumei-demo post-merge
(#548/#551, producer commit in `PINNED_SOURCE.json`).

## What is established (internal consistency only)

- byte-identical vendoring under `PINNED_SOURCE.json` — shape, required
  coverage, duplicates, digest and size binding, stray unpinned files
- exact producer schema (`mumei-demo.migration-readiness/v0`) and readiness
  vocabulary (`ready_for_human_review` / `not_ready` / `not_established`)
- digest-bound inputs resolve byte-exact; the
  requirements→traceability→validation→refinement-candidates chain pins are
  independently recomputed from vendored bytes, never trusted from the report
- requirement classification independently re-derived from vendored
  requirements rows: every atomic requirement (assumed included) classified
  exactly once; open business decisions, unformalized modeling limitations
  and assumed premises visible exactly once — never hidden, duplicated, or
  conflated
- traceability coverage and mutation sensitivity independently recounted
- pack cross-pin for the readiness artifact recomputed byte-exact, exact path
- approval-shaped keys recursively scanned with camelCase/snake/separator
  normalization — positional allowlist keeps canonical mutation/classification
  vocabulary honest without weakening laundering defense elsewhere

## What is NOT established (by construction)

- approval — no externally inspectable human review event exists; every
  approval-shaped state fails closed
- correctness, production or business adequacy
- semantic equivalence — finite host observations never upgrade
- mutation acceptance as correctness — insensitive controls are caution-labeled
  separation-power observations only
- `ready_for_human_review` means reviewer-ready packaging only

## Usage

```bash
python3 scripts/recheck_migration_readiness.py          # human output, exit 1 on any problem
python3 scripts/recheck_migration_readiness.py --json   # machine report
python3 scripts/run_consumer_recheck.py                 # unified run — this lane is required
```

Negative tests (45) cover missing/stale/malformed report, wrong schema,
hidden/duplicate open decisions and requirements, unclassified identity,
stale input digests and chain pins, weakened boundary text, normalized
approval-vocabulary smuggling (camelCase/affixed/deep-nested), correctness
and semantic-equivalence overclaims, mutation insensitivity as correctness,
wrong pack digest/path, schema drift, stray unpinned files, and valid-JSON
malformed shapes — all without tracebacks, all full-repin adversarial so only
the semantic layer can fire.

## Design decisions (consumer scope)

- The recursive approval scan runs over **report bytes**; input artifacts are
  validated structurally instead (chain pins byte-exact, traceability mirror
  approval states exactly `unreviewed`, classification rows re-derived). A
  smuggled approval key inside an input never surfaces as a readiness claim
  consumer-side because the consumer never mirrors input content — only the
  report is the claim surface. The positional allowlist matches exact parent
  paths (never substrings), so canonical visibility/mutation keys outside
  their canonical position still fail closed.
- The unified manifest lane is `required: true` — absence never reads as zero.

## Operational contract: the pinned `created_at`

The wholesale re-derivation compares `created_at` exactly against
`PRODUCER_CREATED_AT` (`"2026-12-04"`). This is deliberate, not incidental:

- the producer schema `mumei-demo.migration-readiness/v0` defines `created_at`
  as deterministic derivation metadata — the content-creation date pinned so
  byte-reproducible regeneration is possible. Within schema v0 the value is a
  constant of the schema, not a timestamp
- the consumer therefore treats the pin as part of schema-v0 exactness: any
  other value is not the evidence being re-checked and fails closed like any
  other divergence
- the coupling is honest and narrow: if the producer ever rotates
  `created_at`, that rotation IS a schema change in substance even if the
  schema string is not bumped. The operational rule is: a producer-created-at
  rotation requires a deliberate consumer-side pin update in the same review
  that re-vendors the evidence — never a silent edit, never a wildcard.
  A wildcard or `!= None` check here would let stale or regenerated-at-any-
  time evidence pass, dissolving the digest-binding discipline the wholesale
  comparison exists to enforce

The same discipline applies to the pinned boundary, approval, and note texts:
they are schema-v0 constants, compared exactly, and rotating any of them is a
reviewed schema-level event, not a content edit.

