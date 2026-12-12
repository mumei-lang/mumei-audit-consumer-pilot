# Werkzeug positive-control consumer integration (2026-12-12)

Status: **digest-pinned consumer byte integration complete; positive-control detection remains inconclusive and independent human adjudication remains pending**

This addendum vendors and integrates the merged Werkzeug multipart-limit
positive-control measurement evidence from `mumei-lang/mumei-demo` PRs
[#853](https://github.com/mumei-lang/mumei-demo/pull/853),
[#856](https://github.com/mumei-lang/mumei-demo/pull/856), and
[#857](https://github.com/mumei-lang/mumei-demo/pull/857). It is consumer-side
closed-world byte pinning plus structural recomputation only. It does not
re-run the pinned Mumei audit, does not execute Werkzeug, does not inspect new
Werkzeug target bytes beyond the pinned upstream evidence, and does not
establish measurement truth beyond the vendored producer evidence boundary.

## Vendored upstream input

The vendored upstream revision is `mumei-lang/mumei-demo` commit
`880cc7c8587b80176dc0ab7af0b48e2af8c66e0e`, the merge commit of #857. The
consumer evidence pack contains 21 vendored files: 17 raw measurement files,
the upstream execution report, the upstream pre-registration document, a
consumer source manifest, and a consumer pinlist. The pinlist has 20 entries
because it does not pin itself; the validator pins the pinlist bytes
separately. The source manifest binds copied bytes to that upstream revision
only; it is provenance metadata only and does not establish producer
chain-of-custody, network authenticity, correctness, adequacy, approval, or
production acceptance.

The upstream measurement itself was the single pre-registered execution bound
to pre-registration merge commit `40ff738f57ba28ad61ee47d71add70aa4cbb46b6`.
Commit distinction, deliberate: the byte copy source commit `880cc7c8587b80176dc0ab7af0b48e2af8c66e0e`
is the evidence-publication merge the artifacts were copied from, while the
run manifest `mumei_demo_commit` `a69e00786199c9ca77817e5d72e6f9efbc969169`
is the machinery merge the measurement itself ran at; the validator pins
both as strict separate equalities.
The consumer validator checks that recorded execution binding, exact target
pins, input snapshot pins, run order, the frozen 28-token audit argv array
shape, the closed 9-key environment allowlist with exact static assignments,
cross-role HOME/TMPDIR union distinctness across construction, probe, and
audit processes, harness-provenance closure including the three-phase venv
probe machinery, environment-check shape, the closed artifact set, strict JSON
parsing, and absence of secret-shaped byte strings. This is evidence
consistency validation, not proof that no unrecorded producer-side execution
existed. Timestamp ordering (audits strictly after the pinned merge-commit
timestamp, vulnerable before patched) is internal-consistency validation of
recorded producer timestamps, never an external time guarantee.

## Containment and parser improvements over the Starlette reference validator

This validator deliberately does not replicate weaknesses of the earlier
Starlette consumer validator:

- **hard-stop contamination pregate**: the whole-bundle symlink/nonregular
  scan runs before any evidence byte is read. On contamination, validation
  hard-stops with zero evidence-byte reads (a byte-identical outside victim
  symlink never becomes a silent pass). The Starlette validator read bundle
  bytes before completing closure.
- **pinlist read closure**: the pinlist itself goes through
  `pinlist_read_closure`/`pin_read_problems` — a symlinked or non-regular
  pinlist is never opened.
- **strict JSON overflow rejection**: `parse_float` is hooked so overflow
  numerics like `1e999` are rejected alongside duplicate keys and
  NaN/Infinity literals. The Starlette validator missed overflow-to-inf.
- **argv-array command validation**: the audit command is validated as the
  frozen 28-token JSON argv array it is — token positions, env assignments,
  output-path binding, forbidden-flag and shell-redirect-token absence — never
  shell-string fragment matching.
- **nonzero exit semantics**: a nonzero audit exit code is valid-but-degraded
  operational evidence mapped into detection-state recomputation, per the
  merged pre-registration; it is never an unconditional invalidation. Only
  duration-over-timeout and malformed timestamps are fail-closed surfaces.

Scope limitation: an active same-directory racing attacker is out of scope —
evidence bundles are read from controlled private copies. Pre-planted
symlinks, dangling symlinks, parent-component symlinks, and non-regular
entries are always closed.

## Independently rechecked machine-surface facts

`metrics/werkzeug-positive-control-multipart-limit/v0.json` is validated by
`scripts/validate_werkzeug_positive_control_multipart_limit.py`. The validator
independently recomputes candidate rows, canonical pre-adjudication buckets,
detection state, input snapshot rows, extraction totals, verification-surface
counts, and report bindings from the pinned raw bytes.

Within those vendored bytes, the following machine-surface facts are
established only as pinned producer-output facts:

- vulnerable run: 14 machine findings;
- patched run: 14 machine findings before independent human adjudication;
- vulnerable-run pre-registered positive-control candidate rows: 0; patched
  rows are outside the positive-control candidate surface, so no patched
  candidate count is reported as a detection measure;
- vulnerable canonical pre-adjudication buckets: 2 unadjudicated machine
  findings, 12 unsupported-or-inconclusive, 0 environment-or-budget failure,
  0 positive-control candidates;
- patched canonical pre-adjudication buckets: 2 unadjudicated machine findings,
  12 unsupported-or-inconclusive, 0 environment-or-budget failure, 0
  positive-control candidates;
- detection state: `inconclusive_environment_or_extraction`;
- adjudication state: `pending_independent_human`;
- both operational surfaces are incomplete: `sansio/multipart.py` has 7
  `unverifiable` per-function verification statuses and `formparser.py` has 10
  `unverifiable` plus 1 `refuted` in each run, even though extraction is
  `full_success` and both process exit codes are zero.

The consumer validator requires the upstream report's exact patched-count line
`14 (incomplete operational surface; not a complete noise-surface count)`. It
also requires the detection-state boundary wording and independent-human
adjudication pending phrases. A missing or altered pinned byte fails closed.

## Interpretation boundary

This integration does **not** establish:

- confirmed detection of the Werkzeug multipart-limit defect;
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

Advisory identifiers (`CVE-2024-49767`, `GHSA-q34m-jh98-gwm2`,
`PYSEC-2026-3417`, `CWE-400`) remain target-selection context only. They are
not proof of defect truth. `default_stream_factory` rows in the machine
findings are not pre-registered multipart candidate semantics.

## Schema-registry tracking refresh

This PR also refreshes the vendored producer schema registry to
`mumei-lang/mumei-demo` commit
`06141a9110c723a41352a16846d0bdceac1c614b`. The refreshed registry contains
`mumei-demo.oss-positive-control-target-manifest/v1`, so the consumer schema
crosscheck has zero integration gaps after classifying the new validator's
schema literal. The rolling v0.7.4 evidence-reference drift pins were refreshed
for the changed profile bytes; this is drift tracking only. This is registry
cross-reference inventory only, not schema correctness, measurement truth, or
production-readiness evidence.

## Consumer tracking regeneration

`metrics/acceptance-vocabulary-audit/v0.json` was regenerated because the new
`.json` evidence and metric files changed the root-scanned population. The scan
population is now 2247 files; acceptance vocabulary counts are 98 canonical, 0
alias, 3 legacy-domain, and 0 unclassified outcomes. This is vocabulary
inventory drift tracking only, not acceptance or outcome-quality evidence.

## Validation commands

```bash
python3 scripts/validate_werkzeug_positive_control_multipart_limit.py --artifact metrics/werkzeug-positive-control-multipart-limit/v0.json
python3 scripts/validate_acceptance_vocabulary_audit.py . metrics/acceptance-vocabulary-audit/v0.json
python3 scripts/validate_schema_registry_crosscheck.py . profiles/schema-registry-crosscheck/v0.json
python3 scripts/validate_schema_registry_crosscheck_tracking.py . metrics/schema-registry-crosscheck-tracking/v0.json
python3 scripts/validate_v074_release_readiness_inventory_drift.py . profiles/v074-readiness-inventory-drift/v0.json
python3 scripts/validate_v074_tag_decision_evidence_index.py . metrics/v074-tag-decision-evidence-index/v0.json
python3 -m pytest tests/test_werkzeug_positive_control_multipart_limit.py -q
```

Expected validator result: `outcome` is `verified` and `problems` is empty.
The pytest lane covers exact metrics, byte-pin mutation detection, containment
mutations (symlink victim byte-identical, pinlist symlink/FIFO, parent
symlink, dangling, directory substitution, closed-set mutations), hard-stop
no-read verification, strict JSON duplicate/non-finite/overflow rejection,
candidate matching, solver bucket mapping, detection-state recomputation
mutations, nonzero-exit degradation semantics with strict-vs-naive nonvacuity,
run-manifest closure mutations (env drift, HOME/TMPDIR cross-role reuse, wrong
order, merge binding, timestamps, probe canonical stdout, construction/probe
build-root cross-field divergence, uv argv0/`--python` token/base interpreter
divergence, exact probe-code mutation, probe-version/uv-version toolchain pin
closure, installation-root derivation, base/venv conflation, pinned-checkout
containment, human-adjudication
tampering), and report binding mutations. Current focused result: `87 passed`.

## Digest pins

| artifact | sha256 | bytes |
| --- | --- | ---: |
| `evidence/werkzeug-positive-control-multipart-limit/CONSUMER_PINLIST.sha256` | `003cc72c7a126a997418c9bcc25bbf24e65be5ed25f250a3fe703893e7467059` | 2199 |
| `evidence/werkzeug-positive-control-multipart-limit/docs/2026-12-12-werkzeug-positive-control-execution.md` | `b57719cf56672dd7aba96a162d4a522496e4280d6eacbcf5cde8a2b907d8a7d0` | 15607 |
| `evidence/werkzeug-positive-control-multipart-limit/docs/2026-12-12-werkzeug-positive-control-preregistration.md` | `d6e547dc1fed2dbae7853b4e3c804823aaf57bc8ddfbb41626433e7d171f8e3e` | 57355 |
| `evidence/werkzeug-positive-control-multipart-limit/raw/input_snapshot_manifest.json` | `cbec065ccee672e98f23927704b754877e730e62ad73b861543b6dd619627f76` | 1935 |
| `evidence/werkzeug-positive-control-multipart-limit/raw/inputs/patched/werkzeug/formparser.py` | `9a4acff23e02631b61b98b4d44fb129ffc71ceca4b2c94657238293cd00605ba` | 15849 |
| `evidence/werkzeug-positive-control-multipart-limit/raw/inputs/patched/werkzeug/sansio/multipart.py` | `7cc1a063d0af3034603602a8cf3d9c048a7488dd84304d8820e061df4ebf11cb` | 11637 |
| `evidence/werkzeug-positive-control-multipart-limit/raw/inputs/vulnerable/werkzeug/formparser.py` | `f6d38540d88e220c2b62d43a17bc01a8c64778d8b6ece58247e3b5b45f61ea0a` | 15305 |
| `evidence/werkzeug-positive-control-multipart-limit/raw/inputs/vulnerable/werkzeug/sansio/multipart.py` | `bbf5cbb3af2dbcfd803bbd3862ae73660ed9374037dd241a65f404e3482c76ea` | 11490 |
| `evidence/werkzeug-positive-control-multipart-limit/raw/run_manifest.json` | `5039580b1d6c70fe6309d2c81f222b2d3f41ff144b15ab34f938bc819dbbfd9d` | 14038 |
| `evidence/werkzeug-positive-control-multipart-limit/raw/target_manifest.json` | `c76390579ba1e1bbadb97382d020f8a669b6f6991b3912f4b0b3724e4191696c` | 7287 |
| `evidence/werkzeug-positive-control-multipart-limit/raw/triage_verdicts.json` | `f424cbc70c07c67c55caf618fb58500dc4852241a7cd825adc3adca6316ca18c` | 15688 |
| `evidence/werkzeug-positive-control-multipart-limit/raw/werkzeug-LICENSE.txt` | `3b49dcee4105eb37bac10faf1be260408fe85d252b8e9df2e0979fc1e094437b` | 1475 |
| `evidence/werkzeug-positive-control-multipart-limit/raw/werkzeug_multipart_patched.audit.json` | `93bbded1266e2a921a55f913826ee9ea725b11f07264b7feec843ed34a2ca58e` | 68691 |
| `evidence/werkzeug-positive-control-multipart-limit/raw/werkzeug_multipart_patched.sarif.json` | `ca06144a51230faa93cd4a32963d64cf835547da7b26853586c68a1e4e66ebad` | 3029 |
| `evidence/werkzeug-positive-control-multipart-limit/raw/werkzeug_multipart_patched.stderr.txt` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | 0 |
| `evidence/werkzeug-positive-control-multipart-limit/raw/werkzeug_multipart_patched.stdout.txt` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | 0 |
| `evidence/werkzeug-positive-control-multipart-limit/raw/werkzeug_multipart_vulnerable.audit.json` | `433767dab066d09da265ac695049f84ccb9a42cbdda0fd580cfb0ea223f9a0a6` | 68811 |
| `evidence/werkzeug-positive-control-multipart-limit/raw/werkzeug_multipart_vulnerable.sarif.json` | `adce3ddd7e6011d8be825bab8d9ad3b320de4e302568c2523f4332a57cc11e8d` | 3029 |
| `evidence/werkzeug-positive-control-multipart-limit/raw/werkzeug_multipart_vulnerable.stderr.txt` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | 0 |
| `evidence/werkzeug-positive-control-multipart-limit/raw/werkzeug_multipart_vulnerable.stdout.txt` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | 0 |
| `evidence/werkzeug-positive-control-multipart-limit/source-manifest.json` | `713882e074c2139573397eee29881b4bfe2640e37e23c5f571bb3a72fcb11442` | 7356 |
| `metrics/werkzeug-positive-control-multipart-limit/v0.json` | `1f1bf6a7abf3d77c2fd6777e4fbd7cba380c242b954fb308f6eee4884670a71f` | 1725 |
| `metrics/acceptance-vocabulary-audit/v0.json` | `51b7fe30073adaa45ed697ec86930db8fe31274bb84f4dc2326e13d6a84ed311` | 89236 |
| `profiles/schema-registry-crosscheck/v0.json` | `de5688425105f0b815f908768c8276c2d566812860bc9091327bd6dc72ee39fd` | 1380 |
| `evidence/schema-registry/mumei-demo-registry-06141a9110c723a41352a16846d0bdceac1c614b.json` | `9888bc2096298120e4a7ccf7be25de26df86d09bb707a7796d393dae5987176d` | 56216 |
| `scripts/validate_werkzeug_positive_control_multipart_limit.py` | `319070d2c76e36d0908705a6adf215c7a24afbda02658de982d90ebd1a22adbd` | 77583 |

These pins are the exact inputs and generated outputs for this integration.
They are historical context for this report, not a requirement that future
revisions keep the same bytes.
