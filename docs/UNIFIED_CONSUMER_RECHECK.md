# Unified consumer evidence re-checking (#85)

One command re-runs every registered independent consumer re-check lane and
emits a single machine-readable report:

```bash
python3 scripts/run_consumer_recheck.py            # report to stdout
python3 scripts/run_consumer_recheck.py --report unified-recheck-report.json
```

Exit code is nonzero unless every **required** lane is `verified` and lane
registration is clean. There is no other invocation surface: no network, no
producer credentials, no per-lane knowledge required.

## What the manifest is

`scripts/recheck_manifest.json` (schema
`mumei-audit-consumer-pilot.recheck-manifest/v0`) is the machine-readable
registry of every supported lane. Per lane it pins:

- `lane_id`, `script`, `argv` — exactly how the lane is invoked;
- `evidence_root` and `pin_file` — where the vendored untrusted bytes live and
  which file carries the producer pin;
- `pin_schema` — the expected pin schema; a drifted or migrated producer pin is
  rejected before the lane even runs;
- `recheck_report_schema` — the exact schema the lane's machine-readable report
  must carry; schema/version drift is rejected;
- `required` — whether the lane gates the aggregate exit code;
- `success` — the exact field/value extraction that counts as a positive lane
  verdict. Exit code 0 alone never counts: a lane exiting 0 without the
  success-shaped report is `not_established`, because exit-code success must
  never launder a non-positive report.

## Per-lane outcome vocabulary

Exactly four outcomes, disjoint by construction:

| outcome | meaning |
|---|---|
| `verified` | exit 0, parseable report of the pinned schema, success extraction matches |
| `failed` | nonzero exit with a parseable report of the pinned schema — the lane itself rendered a negative verdict on the evidence |
| `not_established` | anything else: crash, timeout, unparseable output, exit-0-without-success-match, contradictory surface, schema drift. The lane verdict was never established |
| `missing_evidence` | evidence root or pin file absent before the lane ran |

`not_established` is honestly different from `failed` — a crashed lane is not
evidence of evidence failure — but both fail the aggregate identically.
Neither is ever zero, and neither ever counts as success.

## Aggregate semantics

The report carries per-lane outcomes plus disjoint category counts
(`verified` / `failed` / `not_established` / `missing_evidence`) with visible
denominators (`lanes_registered`, `lanes_run`, `required_total`,
`required_verified`). Lanes are **never** collapsed into a single
approval/correctness/adequacy score: a failing lane stays visible in the
report even when the aggregate fails, and absence of a lane never counts as
success. The aggregate is `verified` only when registration is clean, at
least one required lane exists, and every required lane is `verified`.

## Stale lane registration fails closed

Adding `scripts/recheck_*.py` without a manifest entry is reported as a
registration problem and fails the run — in CI this fails the workflow.
Symmetrically, a manifest entry pointing at a missing script, duplicate lane
ids, and duplicate scripts across lanes are all registration problems. This
is what keeps "the consumer must know which scripts exist" from silently
re-introducing omission.

## What this does not establish

- It does not re-perform any lane's verification — it invokes the per-lane
  independent re-checkers, which remain the unit of evidence interpretation.
- It establishes nothing about approval, correctness, adequacy, business
  suitability, or semantic equivalence of the producer artifacts. A `verified`
  lane means the vendored evidence is internally consistent under independent
  consumer re-checking — nothing more.
- Optional lanes (`required: false`) never gate the aggregate; their outcomes
  are still reported per-lane and never hidden.
