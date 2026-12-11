# Schema-v2 live provenance consumer integration (2026-12-11)

Status: **schema-v2 capture-path facts integrated at consumer byte-pinning level; provider non-emission, wire completeness, historical capture behavior, correctness, and production acceptance remain unestablished**

This addendum vendors and integrates the merged schema-v2 live Lane C provenance
validation evidence from `mumei-lang/mumei-demo` PRs
[#842](https://github.com/mumei-lang/mumei-demo/pull/842),
[#843](https://github.com/mumei-lang/mumei-demo/pull/843), and
[#844](https://github.com/mumei-lang/mumei-demo/pull/844). It is consumer-side
byte pinning and structural recomputation only. It is not a live network
measurement, not a provider-behavior measurement, not an execution of the
upstream implementation, and not proof of measurement truth.

## Vendored upstream input

The vendored upstream revision is `mumei-lang/mumei-demo` commit
`20812652fd13adf93c67c148e5b20d92a00e12cd`, the merge commit of #844. The
consumer evidence pack contains the 12 raw measurement files, the upstream
validation report, the upstream pre-registration document, and a consumer
source manifest. The source manifest binds copied bytes to that upstream
revision only; it does not establish producer chain-of-custody, network
authenticity, correctness, adequacy, approval, or production acceptance.

## Independently rechecked schema-v2 facts

`metrics/lane-c-schema-v2-provenance-live/v0.json` is validated by
`scripts/validate_lane_c_schema_v2_provenance_live.py`. The consumer validator
checks exact file sets, digest pins, upstream git blob identities, strict JSON
and JSONL shapes, sidecar run structure, exact schema-v2 capture-state rows,
coverage binding byte consistency, cache-policy facts, invocation attempt shape,
audit lower-bound consistency, report/preregistration boundary phrases, and the
absence of provider-key-shaped or checkout-local path strings in vendored
evidence.

Within those vendored bytes, the following facts are established only as
capture-path facts:

- both audit-output sidecars contain exactly two observed success events;
- all four observed success events have non-null distinct response IDs;
- all four observed success events have null request IDs;
- all four observed success events record capture state `absent`, source
  `none`, and an empty canonical request-ID header-name row;
- the null-only capture-state reading is `all_null_absent`;
- `coverage.json` uses binding schema
  `mumei-demo.lane-c-llm-provenance-binding/v1` with capture schema
  `mumei-agent.llm-provenance/v2`, and its sidecar digest/byte/run-id/event-count
  rows match the vendored bytes;
- the audit `llm_usage.calls` value is 2 and does not exceed either sidecar's
  observed event count;
- exactly one invocation attempt is present, with exit code 0, outcome
  `success`, null failure signature, empty stderr, and digest-consistent stdout.

These facts narrow the capture-path reading for these measured post-change
calls: a final response-header mapping reached the recorder in the pinned
capture path and contained neither allowlisted request-ID header name. They do
**not** establish provider non-emission, complete wire visibility, universal
provider behavior, or causal attribution. They also do not reinterpret
pre-change historical sidecars.

## Edge-inventory integration

`metrics/independent-reverification-edge-reduction/v0.json` now cross-validates
this schema-v2 lane and embeds its digest, source, capture-state summary,
established facts, non-established facts, and boundary. The pre-change residual
item remains present. A separate residual now records explicitly that even for
the schema-v2 measured audit calls, the wire-level request-ID absence cause is
not resolved: capture-path `absent`/`none`/empty-header rows are vendored, but
provider non-emission and complete wire visibility remain unresolved. The
remaining `not_established` list therefore has 11 items rather than 10; this is
edge **reduction and precision**, not complete erasure and not claim inflation.

`metrics/consumer-trust-report/v1.json` was regenerated mechanically because it
pins the edge-reduction metric digest. `original_links_not_established` remains
10, `current_gap_count` remains 0 under the report's final-state overlay, and
`fully_closed_without_residual_boundary` remains zero.

`metrics/acceptance-vocabulary-audit/v0.json` was regenerated because new
`.json` evidence and metric files changed the root-scanned population. The scan
population is now 2223 files; acceptance vocabulary counts remain 96 canonical,
0 alias, 3 legacy-domain, and 0 unclassified outcomes.

## Schema-registry tracking refresh

This PR also refreshes the vendored producer schema registry to
`mumei-lang/mumei-demo` merge commit
`03119518d3f73078de9e60499018443c9217bc5d` ([#845](https://github.com/mumei-lang/mumei-demo/pull/845)).
That upstream change registered `mumei-demo.lane-c-cache-policy/v0`; together
with the already-registered binding schema v1, the consumer schema-registry
crosscheck now has zero integration gaps. This is registry cross-reference
inventory only, not schema correctness, runtime cache behavior, measurement
truth, or production-readiness evidence.

## Remaining boundary

Still **not established**:

- provider non-emission or any other wire-level cause of request-ID absence;
- complete wire visibility for any audit call;
- universal provider behavior;
- pre-change audit-call capture behavior or reinterpretation of historical
  sidecars;
- network authenticity or producer chain-of-custody beyond source-repository
  byte pinning;
- runtime correctness of the pinned producer implementation;
- correctness, defect absence, finding truth or falsity, extraction quality,
  semantic equivalence, adequacy, approval, productivity, outcome quality,
  provider determinism, or production acceptance.

## Validation commands

```bash
python3 scripts/validate_lane_c_schema_v2_provenance_live.py . metrics/lane-c-schema-v2-provenance-live/v0.json
python3 scripts/validate_independent_reverification_edge_reduction.py . metrics/independent-reverification-edge-reduction/v0.json
python3 scripts/validate_consumer_trust_report_v1.py . metrics/consumer-trust-report/v1.json
python3 scripts/validate_acceptance_vocabulary_audit.py . metrics/acceptance-vocabulary-audit/v0.json
```

Expected result for each command: `outcome` is `verified` and `problems` is
empty. Validation is closed-world byte pinning plus independent structural
recomputation; it is not live network validation.

## Digest pins

| artifact | sha256 | bytes |
| --- | --- | ---: |
| `evidence/lane-c-schema-v2-provenance-live/CONSUMER_PINLIST.sha256` | `4cd32b2149b102e5d4538988f90cb3550cbf5f4350ad1b6dd3e3d5bcbe2d3527` | 1802 |
| `evidence/lane-c-schema-v2-provenance-live/docs/2026-12-11-lane-c-schema-v2-provenance-validation-preregistration.md` | `3a2f707d4d3fac4abdd9d98f231d8567a6090f8b20d4cb89720b3889ef8e3331` | 18495 |
| `evidence/lane-c-schema-v2-provenance-live/docs/2026-12-11-lane-c-schema-v2-provenance-validation.md` | `f14f86a57448c23097f1a1aab569b727f6f8805f2c4f91f590952771698adb19` | 12774 |
| `evidence/lane-c-schema-v2-provenance-live/raw/artifacts/specimens/python/py-05-intutils/audit.json` | `b6442ab457150c3b377199b66d85e9ee203543d2869a5f33f3e7fc089082425d` | 11836 |
| `evidence/lane-c-schema-v2-provenance-live/raw/artifacts/specimens/python/py-05-intutils/audit.md` | `e25c50b92caee8d22114da924d3f930d097e1601681f285fe8f579743609253d` | 1567 |
| `evidence/lane-c-schema-v2-provenance-live/raw/artifacts/specimens/python/py-05-intutils/coverage.json` | `d72eb2521fbeffb99f9bfee6e6c13e1acac27d6a190752293de35749e4dcbee0` | 2607 |
| `evidence/lane-c-schema-v2-provenance-live/raw/artifacts/specimens/python/py-05-intutils/llm-provenance.jsonl` | `7bf54b00890168af93dac09e7b1ac7497da3155f875ab9fc006e7b66b0a7829e` | 2464 |
| `evidence/lane-c-schema-v2-provenance-live/raw/artifacts/specimens/python/py-05-intutils/llm-provenance.markdown.jsonl` | `ccc1bff6994fb6bec24ef707b5f76c9aabfcc01fb73455890508c35d9885e9b9` | 2464 |
| `evidence/lane-c-schema-v2-provenance-live/raw/cache-policy.json` | `20a42b46c81450bf2befeee8a4614d57cebff7961aa2cc9378dde21694e3559b` | 650 |
| `evidence/lane-c-schema-v2-provenance-live/raw/invocations/specimens/python/py-05-intutils/attempt-01.stderr` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | 0 |
| `evidence/lane-c-schema-v2-provenance-live/raw/invocations/specimens/python/py-05-intutils/attempt-01.stdout` | `b48e74bb92701f38a24dfc319bf297ea292ec8b8efb305618992bb367888ce25` | 99 |
| `evidence/lane-c-schema-v2-provenance-live/raw/invocations/specimens/python/py-05-intutils/attempts.jsonl` | `0b77aad8b209a2399fdad0daea0929728aa9deede53b56aa72d83077b92ddca7` | 388 |
| `evidence/lane-c-schema-v2-provenance-live/raw/preflight/metadata.json` | `d6ff126b8a3f5e24bbd429def07820d4b3a03bd3f31e8cb402f3d10173f3dd37` | 712 |
| `evidence/lane-c-schema-v2-provenance-live/raw/preflight/response-body.bin` | `a4b7de88221dfb34355cdfd470903d4fc364ae82d99e2e6cfec869024149dbdc` | 822 |
| `evidence/lane-c-schema-v2-provenance-live/raw/run.json` | `b704d1dad3792e36ca73b2204db8d5efb1232a1892132f3e13a60146de43dd1e` | 1359 |
| `evidence/lane-c-schema-v2-provenance-live/source-manifest.json` | `3c3fd920219945d5bd500eedf17b523055ab74372386d9e1c8c51db881d942fa` | 6041 |
| `metrics/lane-c-schema-v2-provenance-live/v0.json` | `eceff2a49a0e5573ce1bcd2d0aa1ba6e7c293c0e04ba252013a9f83658b3a629` | 14472 |
| `metrics/independent-reverification-edge-reduction/v0.json` | `dc3d3fd82cc5a8f725c0959780d4f7c5a43ae57a8fb7dcbbce6afb2c191d9dd9` | 32557 |
| `metrics/consumer-trust-report/v1.json` | `9d73b8b0f715eabacb1873b1393bc3b7adc2e65c054bc25dc0b6708b040947ce` | 34686 |
| `metrics/acceptance-vocabulary-audit/v0.json` | `29351d6d89dadcb8d6014479cd5f43d86ae6893580e65b386a17f0819e71726e` | 88671 |
| `profiles/schema-registry-crosscheck/v0.json` | `25716bd4816cde9bd42726a905a3e4042f715156cc6db6244aaf772e382e5f78` | 1380 |
| `evidence/schema-registry/mumei-demo-registry-03119518d3f73078de9e60499018443c9217bc5d.json` | `0d20170288db4421e76b4a6d70c81ff8a7d6ae597e12b6ff226f9093cd68105e` | 52447 |
| `scripts/validate_lane_c_schema_v2_provenance_live.py` | `a0ed51d04c6c6fed37245258b68aa72da768371e658d0b1659d6083b6af28cd9` | 33622 |
| `scripts/validate_independent_reverification_edge_reduction.py` | `a902fd32b5f3da23c086684c21add251bed92e30e2f63ad79467f9bc2683f5e8` | 39062 |
| `scripts/build_consumer_trust_report_v1.py` | `83245e511e5d05c33bdea8cfcbcc8cc8ff45c5bf0c8e48404f241d358d283e10` | 9319 |
| `scripts/validate_consumer_trust_report_v1.py` | `0cc2287bde62e61371a1b4c91b58fc4c6328afdd7833b22afc4e0234bfe3fe02` | 3285 |
| `scripts/validate_acceptance_vocabulary_audit.py` | `4a5ff83aae7acdc6583aeadc1a0ae121c582e3d16c9d4fea1f873d3359613bbe` | 14813 |

These pins are the exact inputs and generated outputs for this integration.
They are historical context for this report, not a requirement that future
revisions keep the same bytes.
