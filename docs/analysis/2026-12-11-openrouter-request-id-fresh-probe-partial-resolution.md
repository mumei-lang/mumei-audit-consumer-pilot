# OpenRouter fresh probe and `request_id` partial resolution (2026-12-11)

Status: **fresh consumer-controlled HTTP 200 probe established; `request_id` absence is partially resolved for one direct-HTTP response, while the audit SDK/capture-path cause remains unresolved**

This addendum integrates one newly captured consumer-controlled OpenRouter
preflight probe with the already vendored forward-capture response bodies. The
new probe was exactly one direct-HTTP chat-completion request using the pinned
request body in the evidence pack. It was not an audit-quality measurement,
not a cohort measurement, and not evidence about any historical preflight.

## Fresh HTTP 200 probe

The earlier consumer-controlled probe (`org-key-2026-12-10`) returned HTTP 401
`API key expired.` A repeat probe with a valid OpenRouter credential
(`valid-openrouter-key-2026-12-11`) returned HTTP 200. Its request-body digest is
identical to the failed probe's request-body digest, so the changed outcome is
not attributable to a request-body change within this capture pair.

The capture invocation shape was:

```bash
python3 scripts/capture_openrouter_preflight.py \
  --output-dir evidence/openrouter-preflight-capture/valid-openrouter-key-2026-12-11 \
  --key-env OPENROUTER_API_KEY
```

The credential value was read only from the environment and is not recorded.

For the HTTP 200 response:

- strict parsing of `response-body.bin` yields the exact top-level key set
  `choices, created, id, model, object, provider, service_tier,
  system_fingerprint, usage`;
- no top-level `request_id`, `x-request-id`, or `requestId` key is present;
- the metadata records 16 non-credential response headers, and none is named
  `request-id` or `x-request-id`;
- `request-id` appears only as one token inside the
  `Access-Control-Expose-Headers` value. `Access-Control-Expose-Headers` is a
  CORS exposure list; that token is not itself an emitted request-ID header
  and is not treated as one by the validator;
- the captured `x-generation-id` header value matches the body `id` field;
- the capture script omits credential-like headers but does not omit
  `request-id`/`x-request-id` as a category.

This is byte-pinned operational evidence that, for this single direct-HTTP
response, no request ID appeared in either the response-body top-level keys or
the captured non-credential response headers. It is not cryptographic proof of
network truth and does not generalize to universal provider behavior.

## Forward-capture body-channel observation

The three previously vendored producer-captured HTTP 200 response bodies have
the same top-level key set:

```text
choices, created, id, model, object, provider, service_tier, system_fingerprint, usage
```

No top-level `request_id`/`x-request-id`/`requestId` key is present in any of
those bodies. In each one, the top-level `id` field is the same value as the
metadata `llm_response_id` field. Their metadata `response_headers` objects are
producer-generated filtered views rather than raw wire-header captures, so the
body-key observation is byte-derived while header non-emission for those
historical captures remains unresolved.

## Remaining boundary

Still **not established**:

- universal OpenRouter provider behavior;
- exact reproduction of the producer preflight request shape (the fresh probe
  uses the pinned consumer request shape);
- audit SDK exposure behavior or the audit client's capture-path behavior;
- per-audit-call wire completeness;
- request-ID behavior of the historical producer-captured preflights;
- historical Lane C round4 or prompt round2 preflight bytes, which were never
  recorded and remain unrecoverable;
- network authenticity or producer chain-of-custody for vendored forward bytes;
- correctness, extraction quality, semantic equivalence, adequacy, approval,
  productivity, outcome quality, provider determinism, or production acceptance.

The residual edge item is therefore narrowed, not erased: one fresh direct-HTTP
probe observed no request ID in body keys or captured non-credential headers,
but the original audit-path absence can still involve SDK exposure behavior or
per-call capture limitations.

## Metric integration

`metrics/openrouter-preflight-forward-capture/v0.json` records exact per-capture
body key sets and aggregate body-channel checks.
`metrics/independent-reverification-edge-reduction/v0.json` validates the fresh
probe artifacts, records the successful HTTP 200 probe, removes the
fresh-probe item from `remaining_not_established`, and narrows the residual
`request_id` item without removing it. `metrics/consumer-trust-report/v1.json`
is regenerated mechanically because it pins the edge-reduction metric digest.

Validation commands:

```bash
python3 scripts/validate_openrouter_preflight_forward_capture.py . metrics/openrouter-preflight-forward-capture/v0.json
python3 scripts/validate_independent_reverification_edge_reduction.py . metrics/independent-reverification-edge-reduction/v0.json
python3 scripts/validate_consumer_trust_report_v1.py . metrics/consumer-trust-report/v1.json
```

Expected result for each command: `outcome` is `verified` and `problems` is
empty. Validation is closed-world byte pinning plus independent recomputation
from vendored bytes; it is not network-truth validation.

## Digest pins

| artifact | sha256 | bytes |
| --- | --- | ---: |
| `evidence/openrouter-preflight-capture/org-key-2026-12-10/metadata.json` | `57e49e600e0b507b7ec777218cc3cd42862a9a2f8bdcdfa2cb198f35e1643e9b` | 2334 |
| `evidence/openrouter-preflight-capture/org-key-2026-12-10/request-body.json` | `62ba8b66f943565f6c25c0a027b1da60bb835b4c7e023e988489b0eebc7199e2` | 111 |
| `evidence/openrouter-preflight-capture/org-key-2026-12-10/response-body.bin` | `974194a4844daee103f1eb9c501cd130978252ca65ea74742abd314142b8563a` | 167 |
| `evidence/openrouter-preflight-capture/valid-openrouter-key-2026-12-11/metadata.json` | `f70dad585427928b233824d99b1c5422e2c2fe9c2ac72fad8e34c5c89393dd61` | 2325 |
| `evidence/openrouter-preflight-capture/valid-openrouter-key-2026-12-11/request-body.json` | `62ba8b66f943565f6c25c0a027b1da60bb835b4c7e023e988489b0eebc7199e2` | 111 |
| `evidence/openrouter-preflight-capture/valid-openrouter-key-2026-12-11/response-body.bin` | `1f95719b281c2c026b7915443ec7c1d8b6f6d3c8bc489acb7a849b2497ba4c3c` | 3540 |
| `evidence/openrouter-preflight-capture/CONSUMER_PINLIST.sha256` | `d482b349e87cb7a1f5ae35524f0014e10f6b2f7e1e1c28bc71b0864584d74a68` | 670 |
| `evidence/openrouter-preflight-forward-capture/lane-c-round5-2026-12-10/metadata.json` | `91541e320ad6a94234b4e9f72290b0fd0313bb5eba039649e45b97b859da40f6` | 713 |
| `evidence/openrouter-preflight-forward-capture/lane-c-round5-2026-12-10/response-body.bin` | `aaad4aea8af4892066ad887a86fbf7af524f8b8cbd793d0809557d0203668ab1` | 3751 |
| `evidence/openrouter-preflight-forward-capture/prompt-round3-2026-12-10/metadata.json` | `df81315e1b6f72c520b36f99ae1b9996a048bf8212845aa8263c1a7054540705` | 712 |
| `evidence/openrouter-preflight-forward-capture/prompt-round3-2026-12-10/response-body.bin` | `9eb510557914ebbfc852b6ddc35ec9f53d077b0f684063d01b1ffb3aaf6d6429` | 822 |
| `evidence/openrouter-preflight-forward-capture/lane-c-provenance-live-2026-12-11/metadata.json` | `3c45030f0b4a825023556481dbe384e211ac7df84ddd18d4ae3d67ef8227e316` | 712 |
| `evidence/openrouter-preflight-forward-capture/lane-c-provenance-live-2026-12-11/response-body.bin` | `976a57958f3ccc470663e70fd1dbe6935042703b27f30f7b4a58cc4e45945b79` | 822 |
| `evidence/openrouter-preflight-forward-capture/source-manifest.json` | `ec7ba20cddf88809059ce25a4554f1abb3c202b45bf488e0b6755fa32e540ea7` | 3210 |
| `evidence/openrouter-preflight-forward-capture/CONSUMER_PINLIST.sha256` | `ce01a9c74db40c1e9c206f01da4256a85782c4e24edec24bb87c30f531528e77` | 770 |
| `metrics/openrouter-preflight-forward-capture/v0.json` | `d6b283a8816ec7f040941f70395b89c5e87ee58846c024316580354f8016fb2b` | 10998 |
| `metrics/independent-reverification-edge-reduction/v0.json` | `395b5bdcc9d346dbfe60f1232e796bb2dd96477cbd4b42fc446905ceea7bef61` | 27287 |
| `metrics/consumer-trust-report/v1.json` | `c3ff4d88b30c89e9387e2f336831147ff43a9ccfb252056bbb5db380e89a28a2` | 34686 |
| `scripts/capture_openrouter_preflight.py` | `421b7af50550da220bd51d4b00a990b1653c3248aacfbf6c91acad84343eeaa5` | 3433 |
| `scripts/validate_openrouter_preflight_forward_capture.py` | `325ce5c6feb5c04f85405fa0e9797c81eeee2261ed362a8853640eeed5c4b0e0` | 17671 |
| `scripts/validate_independent_reverification_edge_reduction.py` | `ff68d015f8b410a4037d31dc0052c24c930884bb133fb1709362a812a44226ad` | 32419 |
| `scripts/build_consumer_trust_report_v1.py` | `83245e511e5d05c33bdea8cfcbcc8cc8ff45c5bf0c8e48404f241d358d283e10` | 9319 |
| `scripts/validate_consumer_trust_report_v1.py` | `0cc2287bde62e61371a1b4c91b58fc4c6328afdd7833b22afc4e0234bfe3fe02` | 3285 |

The generated metrics and scripts are pinned as the exact inputs used for this
integration. These pins are historical context for this report, not a claim
that future revisions must keep the same bytes.
