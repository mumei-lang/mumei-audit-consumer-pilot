# Starlette positive-control consumer integration (2026-12-12)

Status: **digest-pinned consumer byte integration complete; positive-control detection remains inconclusive and independent human adjudication remains pending**

This addendum vendors and integrates the merged Starlette form-limit
positive-control measurement evidence from `mumei-lang/mumei-demo` PRs
[#846](https://github.com/mumei-lang/mumei-demo/pull/846),
[#848](https://github.com/mumei-lang/mumei-demo/pull/848), and
[#849](https://github.com/mumei-lang/mumei-demo/pull/849). It is consumer-side
closed-world byte pinning plus structural recomputation only. It does not
re-run the pinned Mumei audit, does not execute Starlette, does not inspect new Starlette target
bytes beyond the pinned upstream evidence, and does not establish measurement
truth beyond the vendored producer evidence boundary.

## Vendored upstream input

The vendored upstream revision is `mumei-lang/mumei-demo` commit
`9de2528ba8c35f75c58ce8b61b364975ffda7ca8`, the merge commit of #849. The
consumer evidence pack contains 21 vendored files: 17 raw measurement files,
the upstream execution report, the upstream pre-registration document, a
consumer source manifest, and a consumer pinlist. The pinlist has 20 entries
because it does not pin itself; the validator pins the pinlist bytes separately. The source manifest binds copied bytes to
that upstream revision only; it does not establish producer chain-of-custody,
network authenticity, correctness, adequacy, approval, or production
acceptance.

The upstream measurement itself was the single pre-registered execution from
machinery merge commit `9c083e5eb5a400025cc8d026536917a323959197`. The
consumer validator checks that recorded execution binding, exact target pins,
input snapshot pins, run order, environment-check shape, command isolation
shape, closed artifact set, and absence of secret-shaped byte strings. This is
evidence consistency validation, not proof that no unrecorded producer-side
execution existed.

## Independently rechecked machine-surface facts

`metrics/starlette-positive-control-form-limit/v0.json` is validated by
`scripts/validate_starlette_positive_control_form_limit.py`. The validator
independently recomputes candidate rows, pre-adjudication buckets, detection
state, operational-surface labels, extraction shape, verification-surface
counts, and report bindings from the pinned raw bytes.

Within those vendored bytes, the following machine-surface facts are
established only as pinned producer-output facts:

- vulnerable run: 18 machine findings;
- patched run: 19 machine findings before independent human adjudication;
- vulnerable-run pre-registered positive-control candidate rows: 0; patched
  rows are outside the positive-control candidate surface, so no patched
  candidate count is reported as a detection measure;
- vulnerable canonical pre-adjudication buckets: 2 unadjudicated machine
  findings, 16 unsupported-or-inconclusive, 0 environment-or-budget failure,
  0 positive-control candidates;
- patched canonical pre-adjudication buckets: 2 unadjudicated machine findings,
  17 unsupported-or-inconclusive, 0 environment-or-budget failure, 0
  positive-control candidates;
- detection state: `inconclusive_environment_or_extraction`;
- adjudication state: `pending_independent_human`;
- both operational surfaces are incomplete because `requests.py` has 29
  `unverifiable` and 1 `refuted` per-function verification statuses in each
  run, even though extraction is `full_success` and both process exit codes are
  zero;
- `formparsers.py` has 15 `verified` per-function statuses in each run.

The consumer validator requires the upstream report's exact patched-count line
`19 (incomplete operational surface; not a complete noise-surface count)`. It
also requires the detection-state explanation, per-function verification
surface, canonical bucket table binding, and independent-human adjudication
boundary phrases. A missing or altered pinned byte fails closed.

## Interpretation boundary

This integration does **not** establish:

- confirmed detection of the Starlette form-limit defect;
- a confirmed machine-surface miss;
- defect truth or defect absence;
- exploitability or non-exploitability;
- correctness of the vulnerable or patched implementation;
- a complete patched-run noise-surface count;
- a true-positive, false-positive, false-negative, or missed-detection rate;
- independent human adjudication, which remains pending and cannot be supplied
  by this consumer validation;
- correctness or completeness of the pinned producer implementation;
- production acceptance.

Advisory identifiers (`CVE-2026-54283`, `GHSA-82w8-qh3p-5jfq`,
`PYSEC-2026-249`, `CWE-770`) remain target-selection context only. They are not
proof of defect truth.


## Schema-registry tracking refresh

This PR also refreshes the vendored producer schema registry to
`mumei-lang/mumei-demo` merge commit
`9de2528ba8c35f75c58ce8b61b364975ffda7ca8`. The refreshed registry contains
`mumei-demo.oss-positive-control-target-manifest/v0`, so the consumer schema
crosscheck has zero integration gaps after classifying the new validator's
schema literal. The rolling v0.7.4 evidence-reference drift pins were refreshed
for the changed profile bytes; this is drift tracking only. This is registry
cross-reference inventory only, not schema correctness, measurement truth, or
production-readiness evidence.

## Consumer tracking regeneration

`metrics/acceptance-vocabulary-audit/v0.json` was regenerated because the new
`.json` evidence and metric files changed the root-scanned population. The scan
population is now 2234 files; acceptance vocabulary counts are 97 canonical, 0
alias, 3 legacy-domain, and 0 unclassified outcomes. This is vocabulary
inventory drift tracking only, not acceptance or outcome-quality evidence.

## Validation commands

```bash
python3 scripts/validate_starlette_positive_control_form_limit.py . metrics/starlette-positive-control-form-limit/v0.json
python3 scripts/validate_acceptance_vocabulary_audit.py . metrics/acceptance-vocabulary-audit/v0.json
python3 scripts/validate_schema_registry_crosscheck.py . profiles/schema-registry-crosscheck/v0.json
python3 scripts/validate_schema_registry_crosscheck_tracking.py . metrics/schema-registry-crosscheck-tracking/v0.json
python3 scripts/validate_v074_release_readiness_inventory_drift.py . profiles/v074-readiness-inventory-drift/v0.json
python3 scripts/validate_v074_tag_decision_evidence_index.py . metrics/v074-tag-decision-evidence-index/v0.json
python3 -m pytest tests/test_starlette_positive_control_form_limit.py -q
```

Expected validator result: `outcome` is `verified` and `problems` is empty.
The pytest lane covers exact metrics, byte-pin mutation detection, source
manifest mutation detection, closed-set mutation detection, strict JSON
duplicate/non-finite rejection, candidate matching, solver bucket mapping, and
verification-surface completeness logic. Current focused result: `46 passed`.

## Digest pins

| artifact | sha256 | bytes |
| --- | --- | ---: |
| `evidence/starlette-positive-control-form-limit/CONSUMER_PINLIST.sha256` | `98e6f9ac6436eb788a1f5077fee59ba464212199a519b4a4d050023c1960f900` | 2160 |
| `evidence/starlette-positive-control-form-limit/docs/2026-12-11-starlette-positive-control-execution.md` | `0a7daa47e69ec460f416dd155859ba50f91a3aebb59d95b895c8b778fa4913c0` | 11063 |
| `evidence/starlette-positive-control-form-limit/docs/2026-12-11-starlette-positive-control-preregistration.md` | `13d027a3a7d6a92c99168741d41690434d7e20abcd91917958de27c4b1b1b788` | 27076 |
| `evidence/starlette-positive-control-form-limit/raw/input_snapshot_manifest.json` | `b69ea3b87cb1efe598672ebc8b5824170b59ed12465ef63b379da4170461495a` | 1883 |
| `evidence/starlette-positive-control-form-limit/raw/inputs/patched/starlette/formparsers.py` | `748b5a89cb7ab2a54b994b3cd9d96db0b5250f33c0481a193c807cc722257ec6` | 12079 |
| `evidence/starlette-positive-control-form-limit/raw/inputs/patched/starlette/requests.py` | `8691b01ae49ecfa085fe6419343678f73b77c92fc63a411106a77d8e9bf0ac44` | 12708 |
| `evidence/starlette-positive-control-form-limit/raw/inputs/vulnerable/starlette/formparsers.py` | `02ce7ad4d0c090cedc6fda32a8efe2b14bd40c24eba92f70aa9be7979a8606dc` | 11143 |
| `evidence/starlette-positive-control-form-limit/raw/inputs/vulnerable/starlette/requests.py` | `8ff5749426520d23b0ed5960ff591bcca59c32c3b2a4cf3543578a968b0b35f6` | 12303 |
| `evidence/starlette-positive-control-form-limit/raw/run_manifest.json` | `29628c1d83e14288d1ca26b2fc51e5c12cecea86fc8dcbce8f47e98e106add4d` | 4406 |
| `evidence/starlette-positive-control-form-limit/raw/starlette-LICENSE.md` | `dcb95677a02240243187e964f941847d19b17821cf99e5afae684fab328c19bf` | 1518 |
| `evidence/starlette-positive-control-form-limit/raw/starlette_form_patched.audit.json` | `cf0c34c23bf2476c450bef77933acfa72033829cfd96e6c195c577074f097a24` | 108339 |
| `evidence/starlette-positive-control-form-limit/raw/starlette_form_patched.sarif.json` | `c521c65af3a448ab6d7ac5bcf0a1d117fa9bc86f870e02d0505d9d36c9fa19ae` | 3026 |
| `evidence/starlette-positive-control-form-limit/raw/starlette_form_patched.stderr.txt` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | 0 |
| `evidence/starlette-positive-control-form-limit/raw/starlette_form_patched.stdout.txt` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | 0 |
| `evidence/starlette-positive-control-form-limit/raw/starlette_form_vulnerable.audit.json` | `5792491dec32dbacb7f37c74aeeccfcf9d22ea2a52185875855133979b1b1e16` | 106268 |
| `evidence/starlette-positive-control-form-limit/raw/starlette_form_vulnerable.sarif.json` | `85f001d6b3dc835947ada317b0f5369ebac5113f0cf13c27823a71868cb47354` | 3026 |
| `evidence/starlette-positive-control-form-limit/raw/starlette_form_vulnerable.stderr.txt` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | 0 |
| `evidence/starlette-positive-control-form-limit/raw/starlette_form_vulnerable.stdout.txt` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | 0 |
| `evidence/starlette-positive-control-form-limit/raw/target_manifest.json` | `346c4d5e6ed5da701a49ef198eb0ff11d9ea49298538cc620782b13ea200664f` | 6225 |
| `evidence/starlette-positive-control-form-limit/raw/triage_verdicts.json` | `59c534c5e4ecd08656a034af72eba622786ebce788ae788343e00c77520fd391` | 21513 |
| `evidence/starlette-positive-control-form-limit/source-manifest.json` | `888f0f51b9f3ced51d980cd99ba8a6afcafacf94135cfecba46b2c36a18184e3` | 7210 |
| `metrics/starlette-positive-control-form-limit/v0.json` | `beaa06890c3dd2823269ef2997d3c70864d4eb52e4e95775957d560d13d84409` | 1708 |
| `metrics/acceptance-vocabulary-audit/v0.json` | `58398c07834eda6bbfa45846fb93b2c01a3bafbb45fc53ba316558cee8f19653` | 88952 |
| `profiles/schema-registry-crosscheck/v0.json` | `4dcdd0f25e540d9af366fa60d53615c9b5b1ec5272d59aa59f9642712780baa9` | 1380 |
| `evidence/schema-registry/mumei-demo-registry-9de2528ba8c35f75c58ce8b61b364975ffda7ca8.json` | `29f93e10c1af4b18e51d5b35bac0a57bd8531cd721e6f2275f71aede48f1a364` | 53030 |
| `scripts/validate_starlette_positive_control_form_limit.py` | `4996f595a820d8aecae6c98645cdbee4412676c79bd140d1fa08e8a99ed193fa` | 43393 |

These pins are the exact inputs and generated outputs for this integration.
They are historical context for this report, not a requirement that future
revisions keep the same bytes.

## Addendum 2026-12-12: validator containment migration re-pin

`scripts/validate_starlette_positive_control_form_limit.py` was migrated in
the R3c containment batch: whole-root contamination gating (symlink and
non-regular entry detection that never follows the carriers it detects) now
runs before the first byte of `CONSUMER_PINLIST.sha256` or any pinned target
is read, closing the read-before-gate boundary violation. This is a
containment hardening change only: no measurement raw evidence, vendored
artifact, verdict, bucket, detection state, or boundary text was modified,
and validator output for the committed valid evidence is byte-identical.

The digest-pin table above is historical context for this report and remains
byte-immutable. The current post-migration pin for the validator script is:

| artifact | sha256 | bytes |
| --- | --- | ---: |
| `scripts/validate_starlette_positive_control_form_limit.py` | `7ca41ab580a80f0aebfc30343316648206b416ffa28394710d42d632c4c2af89` | 44119 |

All other pins in the historical table are unaffected.
