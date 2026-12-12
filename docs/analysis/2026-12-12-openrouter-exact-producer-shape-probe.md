# OpenRouter exact producer-shape probe and request-ID narrowing (2026-12-12)

Status: **exact producer-preflight request-shape probe integrated; request-ID absence is narrowed for one fresh direct-HTTP response, while provider universality, audit-call wire completeness, SDK behavior, historical network truth, and chain-of-custody remain unresolved**

This addendum integrates exactly one newly captured consumer-controlled
OpenRouter chat-completion probe using the reconstructed producer preflight
request-body shape (not a claim of full TLS/header/wire identity). It is not an audit-quality measurement, not a cohort
measurement, not a replay of any historical preflight, and not evidence about
audit-call request shapes. No historical missing byte is recovered.

## Exact request-shape reconstruction

The producer preflight script is vendored as
`evidence/openrouter-preflight-capture/producer-capture-openrouter-preflight.py`
from `mumei-lang/mumei-demo` commit
`9de2528ba8c35f75c58ce8b61b364975ffda7ca8`, path
`scripts/capture_openrouter_preflight.py`. At integration time its bytes were
copied without modification; the consumer validator now pins those bytes and
statically checks the producer `_request_body` AST key order, exact constant
values, OpenRouter-only `usage` insertion, `return body`, and
`json.dumps(body).encode()` serialization expression. The producer script is
not executed consumer-side.

The three vendored producer forward captures (`lane-c-round5-2026-12-10`,
`prompt-round3-2026-12-10`, and `lane-c-provenance-live-2026-12-11`) each record
`attempts: 1` and `compatibility_dropped: []`. Therefore their initial request
body is also their only producer preflight request body within the pinned
capture metadata. The validator independently reconstructs that initial
OpenRouter request body and requires exact byte equality with the new probe's
`request-body.json`:

- 233 bytes;
- sha256 `ac81db4f02badd614df8edd70d93e176684163ede22b51ab15474887a91b5ce5`;
- model `openai/gpt-6-luna`;
- `temperature: 0`, `seed: 0`, `max_tokens: 32`;
- `response_format: {"type": "json_object"}`;
- `usage: {"include": true}`;
- the fixed producer preflight user message.

This establishes byte-level reproduction of the reconstructed producer
preflight request-body shape for the new probe. It does not prove that any historical
network peer actually received the historical bytes, because those request bytes
were not themselves recorded historically.

## Fresh exact-shape HTTP 200 probe

The probe capture directory is
`evidence/openrouter-preflight-capture/producer-shape-2026-12-12/`. The capture
invocation shape was:

```bash
python3 scripts/capture_openrouter_preflight.py \
  --output-dir evidence/openrouter-preflight-capture/producer-shape-2026-12-12 \
  --key-env OPENROUTER_API_KEY \
  --request-shape producer-preflight-v0
```

The credential value was read only from the environment and is not recorded.
Exactly one provider request was made for this capture. The capture script
refuses to overwrite existing evidence files and withholds the response body if
the exact credential bytes/value appear in response content or in a non-omitted response header; credential-echoing non-omitted headers are excluded rather than recorded. This is a plaintext exact-match check only; partial, encoded, or otherwise transformed credential echoes are not guaranteed to be detected.

For the HTTP 200 response:

- strict parsing of `response-body.bin` yields the exact top-level key set
  `choices, created, id, model, object, provider, service_tier,
  system_fingerprint, usage`;
- no top-level `request_id`, `x-request-id`, or `requestId` key is present;
- the metadata records 16 non-credential response headers, and none is named
  `request-id` or `x-request-id`;
- `request-id` appears only as one token inside the
  `Access-Control-Expose-Headers` value. That CORS exposure-list token is not
  itself an emitted request-ID header and is not treated as one;
- the captured `x-generation-id` header value matches the body `id` field;
- credential-like response headers are omitted by the capture script.

This is byte-pinned operational evidence that, for this single exact-producer-
shape direct-HTTP response, no request ID appeared in either the response-body
top-level keys or the captured non-credential response headers. It is consistent
with provider non-emission for that request shape at that capture time. It is
not cryptographic proof of network truth and does not generalize to universal
provider behavior.

## Narrowed but still open request-ID boundary

The exact producer-preflight request-shape reproduction sub-boundary from the
2026-12-11 fresh-probe report is now resolved for the probe input shape. The
request-ID absence cause is therefore narrowed for the producer-preflight shape:
if the historical preflights used the same reconstructed one-attempt shape, a fresh
exact-shape direct response did not expose either `request-id` or
`x-request-id` in the captured non-credential header surface.

Still **not established**:

- universal OpenRouter provider behavior;
- provider behavior at the historical capture times;
- cryptographic network authenticity or producer chain-of-custody;
- audit SDK exposure behavior or the audit client's capture-path behavior;
- request-ID behavior for audit LLM calls, whose request shape differs from the
  producer preflight probe;
- per-audit-call wire completeness;
- historical Lane C round4 or prompt round2 preflight bytes, which were never
  recorded and remain unrecoverable;
- correctness, extraction quality, semantic equivalence, adequacy, approval,
  productivity, outcome quality, provider determinism, or production acceptance.

Accordingly, `remaining_not_established` in the edge-reduction metric remains
11 items. This addendum narrows a sub-boundary; it does not close the
pre-change audit-capture or schema-v2 audit-call request-ID residual items.

## Metric integration

`metrics/independent-reverification-edge-reduction/v0.json` now contains
`openrouter_preflight.producer_shape_probe` with exact artifact pins, the
independently reconstructed request-body digest, exact response-body key
inventory, captured non-credential header names, producer-script byte binding,
and 21 closed-world consistency checks. The validator requires all 21 checks
to be true.

`metrics/consumer-trust-report/v1.json` is regenerated mechanically because it
pins the edge-reduction metric digest. `metrics/acceptance-vocabulary-audit/v0.json` is regenerated mechanically because the rolling scan surface now
contains the new JSON evidence files; acceptance vocabulary counts remain
`acceptance_canonical=97`, `legacy_domain_outcome=3`, `acceptance_alias=0`,
and `unclassified_outcome=0`.

The 2026-12-11 fresh-probe report is not rewritten. Its pin table remains
historical context for the artifacts that existed in that integration. The
rolling pinlist and newly added probe artifacts are validated in this
edge-reduction lane instead of being retroactively inserted into that report.

Validation commands:

```bash
python3 scripts/validate_independent_reverification_edge_reduction.py . metrics/independent-reverification-edge-reduction/v0.json
python3 scripts/validate_consumer_trust_report_v1.py . metrics/consumer-trust-report/v1.json
python3 scripts/validate_acceptance_vocabulary_audit.py . metrics/acceptance-vocabulary-audit/v0.json
python3 -m pytest -q tests/test_capture_openrouter_preflight.py tests/test_independent_reverification_edge_reduction.py tests/test_openrouter_preflight_forward_capture.py tests/test_consumer_trust_report_v1.py tests/test_acceptance_vocabulary_audit.py
```

Expected validator result for each validator command: `outcome` is `verified`
and `problems` is empty. The focused pytest result at integration time was
`160 passed`. Validation is closed-world byte pinning plus independent
recomputation from vendored bytes; symlinked evidence path components or entries
are rejected before hashing, and validation is not network-truth validation.

## Digest pins

### Immutable probe artifact pins

These rows are exact current-byte requirements for the immutable vendored probe
evidence:

| artifact | sha256 | bytes |
| --- | --- | ---: |
| `evidence/openrouter-preflight-capture/producer-capture-openrouter-preflight.py` | `876c3a9f5a956917bb49d0d07a2ab966c504e0f011d2b0f2d13fe51a6851eb03` | 7715 |
| `evidence/openrouter-preflight-capture/producer-shape-2026-12-12/metadata.json` | `e8001face087727304e5221b0bdc780e36f1ffb004ce7d534c0560434bb7be88` | 2756 |
| `evidence/openrouter-preflight-capture/producer-shape-2026-12-12/request-body.json` | `ac81db4f02badd614df8edd70d93e176684163ede22b51ab15474887a91b5ce5` | 233 |
| `evidence/openrouter-preflight-capture/producer-shape-2026-12-12/response-body.bin` | `3a61b9b1666cd4fbe4a30a4b8da373be7d0480a318363175ee73c9e57f852e6b` | 3760 |

### Integration-time rolling artifact pins

These rows record the exact rolling artifact bytes at this integration. They
are historical context for this report, not a requirement that future rolling
metrics, pinlists, scripts, or validators keep these bytes. Current rolling
artifacts are validated by their own lanes; the edge-reduction validator also
hard-pins the current byte identity of its direct evidence pinlists and the
integrated downstream evidence pinlists until the next reviewed pinlist update.

| artifact | sha256 | bytes |
| --- | --- | ---: |
| `evidence/openrouter-preflight-capture/CONSUMER_PINLIST.sha256` | `c99276498cd042944cf9be2709463a54bc352d9beb27dc39acedb861da688ecc` | 1118 |
| `metrics/independent-reverification-edge-reduction/v0.json` | `348777794d833c41aa1d72f3939b4404e78e01364385baf3182b39f1bad88ccc` | 38409 |
| `metrics/consumer-trust-report/v1.json` | `965a9a9c6d8dd6585252010c065ee8dedcadde28d0a4b2902d1b54660db745e3` | 34686 |
| `metrics/acceptance-vocabulary-audit/v0.json` | `46f36e5f046b3234adc53a8d1e9f93f34275c7040ae667e1b9b197c819b8564f` | 88952 |
| `scripts/capture_openrouter_preflight.py` | `fa9e03246dd6d70f9112acf24c547a12f6d947993a9dbf4bd4c619c1d4edeb3d` | 6489 |
| `scripts/validate_independent_reverification_edge_reduction.py` | `e6f65f4ea6c062e842b5e8c55ccbc3ca364256a60314bfc4d9a23e65f69b00f4` | 53864 |
| `scripts/evidence_containment.py` | `d6036048918650506baf7a4df5088b2c0816921c0fabab37e3309c9a9f4b40cd` | 2248 |
| `scripts/validate_openrouter_preflight_forward_capture.py` | `f578769612779b7e544b6a130f1402d5977cd680ff47c75f8f6d35944dab8209` | 18332 |
| `scripts/validate_lane_c_schema_v2_provenance_live.py` | `e5ff7e23a886647e3a5ee94bcfc7291bc67ed5e9538a5b7e440c9d93cff6a289` | 34309 |
| `scripts/validate_llm_provenance_capture_static.py` | `88fc32a0bc93d56a408ca790a70cc89dbdabe8b1e0d8e5b0c4410d8f4066ca7d` | 17293 |

These pins bind the exact inputs and generated metrics used for this
integration. They are operational evidence pins, never correctness, approval,
production-acceptance, or universal provider-behavior claims.

### R5a containment migration transparent supersession addendum (2026-12-12)

The rolling rows above are historical context by this document's own
designation and remain byte-immutable. After this integration, the three
capture validators were migrated onto the canonical zero-byte hard-stop
containment composition (`bundle_entry_gate` gate-first in `compute()`) —
a read-boundary containment change only: verdict/status/detail semantics on
clean vendored evidence are byte-identical, and no evidence byte, raw
capture, or historical row anywhere was rewritten. The superseded rolling
script rows and their exact post-migration byte identity are:

| artifact | sha256 | bytes |
| --- | --- | ---: |
| `scripts/validate_openrouter_preflight_forward_capture.py` | `a6030e82130934211842d96668ecdbcce682a188244f8df2412cdce1c0258ec1` | 18793 |
| `scripts/validate_lane_c_schema_v2_provenance_live.py` | `565c81efe1da0e0d6b66ef74f10f4b7126a79e8e9bcb54f1f31bbd2e2365e0d3` | 34813 |
| `scripts/validate_llm_provenance_capture_static.py` | `ff4b07d4173ff34665df0388678ab74ce381e6fd4f16b20008913e3d64fd1cbc` | 17765 |

These addendum triples record the exact current validator bytes at the R5a
migration; like the rolling rows they supersede, they are operational
evidence pins, never correctness, approval, production-acceptance, or
universal provider-behavior claims.

### R5b containment migration transparent supersession addendum (2026-12-12)

The rolling rows and the R5a addendum rows above are historical context by
this document's own designation and remain byte-immutable. After this
integration, `validate_independent_reverification_edge_reduction.py` was
migrated onto the canonical zero-byte hard-stop containment composition
(`bundle_entry_gate` over all seven vendored evidence trees before any
evidence byte read in `compute()`) — a read-boundary containment change
only: verdict/status/detail semantics on clean vendored evidence are
byte-identical, and no evidence byte, raw capture, or historical row
anywhere was rewritten. The superseded rolling script row and its exact
post-migration byte identity is:

| artifact | sha256 | bytes |
| --- | --- | ---: |
| `scripts/validate_independent_reverification_edge_reduction.py` | `30502f425286a984ac0638f9415f08c83d8d282704e4fff8f02511dea006ddac` | 54452 |

This addendum triple records the exact current validator bytes at the R5b
migration; like the rolling rows it supersedes, it is an operational
evidence pin, never correctness, approval, production-acceptance, or
universal provider-behavior claims.
