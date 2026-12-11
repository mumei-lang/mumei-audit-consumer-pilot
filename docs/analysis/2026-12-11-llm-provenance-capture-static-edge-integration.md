# LLM provenance capture static edge integration (2026-12-11)

Status: **prospective capture-path mismatch narrowed at static byte-pinned implementation-shape level; live provider emission, historical audit captures, and per-audit-call wire completeness remain unresolved**

This addendum integrates the merged
[mumei-agent#1730](https://github.com/mumei-lang/mumei-agent/pull/1730)
request-ID capture hardening into the consumer independent-reverification edge
inventory. It is a consumer-side byte-pinning and static source-shape check. It
is not a live provider measurement, not a rerun of the upstream test suite, and
not proof of runtime correctness.

## Upstream source input

The vendored upstream source input is `mumei-lang/mumei-agent` merge commit
`b0cd42a6d65469e655913cb3bcdac06797dd3d0c` for PR #1730. The three vendored
upstream files have these git blob identities at that commit:

| copied artifact | upstream path | git blob |
| --- | --- | --- |
| `agent/config.py` | `agent/config.py` | `c5314db2d71b3e00d7de42209432017a2f68caf2` |
| `agent/llm_provenance.py` | `agent/llm_provenance.py` | `33e1f467584911b51e2a95a2705db403070424e4` |
| `docs/analysis/2026-12-11-llm-provenance-request-id-header-capture.md` | same path upstream | `9f0b4786febe31e780710cd95d13f64b33d9a6a4` |

The source manifest is operational provenance metadata only. It binds the
copied bytes to that upstream revision; it does not establish network truth or
correctness.

## Static capture-path lane

`metrics/llm-provenance-capture-static/v0.json` is validated by
`scripts/validate_llm_provenance_capture_static.py`. The validator checks the
exact vendored bytes, exact artifact set, source manifest consistency, Python
syntax, and explicit structural invariants in the pinned source. In particular,
the pinned implementation source statically contains these facts:

- the request-ID header allowlist is exactly `x-request-id` and `request-id`;
- the response-capture helper iterates that allowlist and does not copy
  wholesale header mappings;
- retained header values are length-bounded before validation;
- matching values across the two distinct header names are accepted;
- conflicting distinct values are classified as conflict and fail closed to
  `null` before any SDK `_request_id` fallback;
- malformed values fail closed to `null`;
- success recording passes captured final response headers into the existing
  v1 `request_id` field;
- direct raw-response accessors are excluded by detecting the SDK raw-response
  control header rather than adding that header;
- successful streaming rows remain outside this minimum capture slice;
- retry collapse and streaming/alternate-accessor limitations remain explicit.

These are **static structural** facts about pinned source bytes. The consumer
validator uses syntax/string-shape checks over exact bytes; it does not execute
the upstream implementation and does not prove all runtime behavior. Upstream
mock-transport tests and live provider behavior are outside this consumer lane.

## Edge-inventory integration

`metrics/independent-reverification-edge-reduction/v0.json` now embeds the
capture-static lane, validates it independently, and narrows the residual
`request_id` item. The item is **not removed**. It now says, in machine-readable
form, that the residual concerns pre-change audit captures: the pinned
post-change source reads both header names prospectively, while historical
sidecars predate the change and live provider emission plus per-audit-call wire
completeness remain unresolved.

`metrics/openrouter-preflight-forward-capture/v0.json` was regenerated only to
make the temporal scope of its existing boundary precise. The three vendored
preflight captures still predate the upstream capture hardening. Their body-key
observations are unchanged, and their header/channel absence remains unresolved
for those pre-change captures.

`metrics/consumer-trust-report/v1.json` was regenerated mechanically because it
pins the edge-reduction metric digest. `fully_closed_without_residual_boundary`
remains zero and `original_links_not_established` remains ten.

`metrics/acceptance-vocabulary-audit/v0.json` was regenerated because the new
evidence manifest and metric JSON files changed the root-scanned `.json`
population. The scan population is now 2215 files; acceptance vocabulary counts
remain 96 canonical, 0 alias, 3 legacy-domain, and 0 unclassified outcomes.

## Remaining boundary

Still **not established**:

- live OpenRouter or other provider emission of `request-id` or
  `x-request-id` in actual audit calls;
- per-audit-call wire completeness;
- historical audit-call request IDs, which remain unrecoverable when never
  recorded;
- SDK exposure behavior in the preflight capture path on any emitted headers
  in the historical preflight captures;
- the behavior of the pre-change audit SDK/capture path on any emitted headers
  in historical audit sidecars;
- universal provider behavior;
- network authenticity or producer chain-of-custody for vendored forward bytes;
- runtime correctness beyond the pinned static source shape and upstream test
  evidence;
- correctness, extraction quality, semantic equivalence, adequacy, approval,
  productivity, outcome quality, provider determinism, or production acceptance.

## Validation commands

```bash
python3 scripts/validate_llm_provenance_capture_static.py . metrics/llm-provenance-capture-static/v0.json
python3 scripts/validate_openrouter_preflight_forward_capture.py . metrics/openrouter-preflight-forward-capture/v0.json
python3 scripts/validate_independent_reverification_edge_reduction.py . metrics/independent-reverification-edge-reduction/v0.json
python3 scripts/validate_consumer_trust_report_v1.py . metrics/consumer-trust-report/v1.json
python3 scripts/validate_acceptance_vocabulary_audit.py . metrics/acceptance-vocabulary-audit/v0.json
```

Expected result for each command: `outcome` is `verified` and `problems` is
empty. Validation is closed-world byte pinning plus independent recomputation;
it is not live network validation.

## Digest pins

| artifact | sha256 | bytes |
| --- | --- | ---: |
| `evidence/mumei-agent-llm-provenance-capture/agent/config.py` | `fa34ffe2cf15aae663b2be2e91155a90b3c3398d53b52835bc21b4d0561a00ce` | 17285 |
| `evidence/mumei-agent-llm-provenance-capture/agent/llm_provenance.py` | `f0ef11fb761a3dcf9a314d21c5d75a5a267e55f55577294ab0469bed4ea4b0de` | 18486 |
| `evidence/mumei-agent-llm-provenance-capture/docs/analysis/2026-12-11-llm-provenance-request-id-header-capture.md` | `760985e5a2c919352219adaf9b222b9c197479fb21856eae394165312fce9038` | 4934 |
| `evidence/mumei-agent-llm-provenance-capture/source-manifest.json` | `13faccf0f2297a32d92eaf63f4130536b10fc1258b7fe9615ba1bbcc5285d24c` | 1230 |
| `evidence/mumei-agent-llm-provenance-capture/CONSUMER_PINLIST.sha256` | `f25989e2db12ee477bfa5561418071aab1449f2477e53052c9c3b482bb16ffb8` | 412 |
| `metrics/llm-provenance-capture-static/v0.json` | `33f43d4207f6e271d901b8ba42b42e7f70153316b99270977e18c187bd1ae7e5` | 4472 |
| `metrics/openrouter-preflight-forward-capture/v0.json` | `0ebbe5ba7c3885dfde726c54064e97d80bfe8d161604268d264862087ff19362` | 10995 |
| `metrics/independent-reverification-edge-reduction/v0.json` | `490caff834cec691b52f5ae987df0fbf6dd5dc6842023ffad1ed846ec2f2e63e` | 29546 |
| `metrics/consumer-trust-report/v1.json` | `44dd0fa1f72d5fd1fc39635372cd0a1d5dc3d280bb0347727eb632eacb3c7081` | 34686 |
| `metrics/acceptance-vocabulary-audit/v0.json` | `b9bdb578a03879c58bd225f997096b209fd7c66aaf97c7de9baf18a95d19c313` | 88671 |
| `scripts/validate_llm_provenance_capture_static.py` | `77e778f8b27f6f1bb528a71fd151d12ea621fbc985b92c155053b4f68b720377` | 16609 |
| `scripts/validate_openrouter_preflight_forward_capture.py` | `e7b5f00f3d2d3376127a44589cb55b41d63b6ede1b54a0a15543f0876107e3bd` | 17668 |
| `scripts/validate_independent_reverification_edge_reduction.py` | `983db82d00e849603bb9d3450be50240b72ad78906f7861db3088564cb3527ec` | 35163 |
| `scripts/build_consumer_trust_report_v1.py` | `83245e511e5d05c33bdea8cfcbcc8cc8ff45c5bf0c8e48404f241d358d283e10` | 9319 |
| `scripts/validate_consumer_trust_report_v1.py` | `0cc2287bde62e61371a1b4c91b58fc4c6328afdd7833b22afc4e0234bfe3fe02` | 3285 |
| `scripts/validate_acceptance_vocabulary_audit.py` | `4a5ff83aae7acdc6583aeadc1a0ae121c582e3d16c9d4fea1f873d3359613bbe` | 14813 |

These pins are the exact inputs and generated outputs for this integration.
They are historical context for this report, not a requirement that future
revisions keep the same bytes.
