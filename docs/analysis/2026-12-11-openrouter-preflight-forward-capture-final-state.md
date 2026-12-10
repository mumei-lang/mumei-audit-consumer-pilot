# OpenRouter preflight forward raw-byte capture final state

Date: 2026-12-11.

## Scope

This addendum updates the preflight edge left by
`2026-12-10-independent-reverification-edge-reduction.md` without rewriting
that historical report. No new LLM call was made for this consumer lane. The
lane vendors, byte-for-byte, preflight artifacts already published in
`mumei-lang/mumei-demo` measurement evidence.

This is byte-pinning and internal-consistency evidence only. It does not
recover the historical Lane C round4 or prompt-round2 preflight bytes, does
not cryptographically prove that the producer actually received these bytes
from OpenRouter, and is not per-audit-call wire evidence. It is never
correctness, extraction-quality, semantic-equivalence, adequacy, approval,
or production-acceptance evidence. Repeated HTTP 200 captures and response-ID
presence are not provider-determinism evidence.

## Result

Three later measurement preflights now have consumer-vendored raw response
bodies and metadata:

| capture | source merge | metadata status | response ID in body/metadata | request ID |
|---|---|---:|---:|---:|
| Lane C round 5 preflight | `mumei-demo` `f3669d3d97c9e96ce586f6568f349b5f3be6d63b` | 200 | present, matching | absent |
| prompt round 3 preflight | `mumei-demo` `542f9fadd6f63416ba827045635f3d55fd7b3694` | 200 | present, matching | absent |
| Lane C live provenance validation preflight | `mumei-demo` `67697e2925ef3d05bcc1cdeed5c91b5c7b7d36c9` | 200 | present, matching | absent |

For all three captures, the vendored metadata records HTTP 200, `ok: true`,
empty `compatibility_dropped`, endpoint host `openrouter.ai`, model
`openai/gpt-6-luna`, a non-null response ID exactly matching the response-body
`id`, and a null request ID. The response-body digest and byte length recorded
in metadata match the vendored body bytes. The safe response-header subset has
no `x-request-id` entry and no credential-like header names.

This establishes forward raw-byte vendoring and byte-level internal
consistency for these three later captures. It does **not** establish the
cause of request-ID absence. The correct reading remains
`unresolved_provider_or_capture`: provider non-emission, SDK exposure behavior,
and capture-path limitations are not distinguished by these artifacts.

## Historical boundary preserved

The historical Lane C round4 and prompt-round2 preflight response bytes were
never recorded and remain unrecoverable. The 2026-12-10 expired-key probe
remains a historical artifact of that date. This addendum supersedes only the
then-current consumer-probe outcome in which the newly attempted probe returned
HTTP 401; it does not alter the original probe bytes or the historical
`not_established` facts.

## Validation

`metrics/openrouter-preflight-forward-capture/v0.json` is independently
recomputed from the vendored bytes by:

```bash
python3 scripts/validate_openrouter_preflight_forward_capture.py \
  "$PWD" metrics/openrouter-preflight-forward-capture/v0.json
```

Expected result at this revision: `outcome: verified`, `problems: []`.
Validation means the vendored bytes, digest pins, metadata/body consistency,
and stated boundaries match. It is not a network-truth or correctness verdict.

Consumers with a `mumei-demo` checkout can independently compare the copied
bytes against the source git blobs without rerunning any provider call, for
example:

```bash
cd mumei-demo
git show f3669d3d97c9e96ce586f6568f349b5f3be6d63b:docs/analysis/evidence/lane-c-round5-2026-12-10/preflight/response-body.bin | sha256sum
# must print aaad4aea8af4892066ad887a86fbf7af524f8b8cbd793d0809557d0203668ab1
```

The analogous source paths and git blob IDs for all six copied files are in
`evidence/openrouter-preflight-forward-capture/source-manifest.json`.

## Digest pins

Paths are repository-relative. Each row pins sha256 and byte length.

| artifact | sha256 | bytes |
|---|---|---:|
| `evidence/openrouter-preflight-forward-capture/CONSUMER_PINLIST.sha256` | `ce01a9c74db40c1e9c206f01da4256a85782c4e24edec24bb87c30f531528e77` | 770 |
| `evidence/openrouter-preflight-forward-capture/lane-c-provenance-live-2026-12-11/metadata.json` | `3c45030f0b4a825023556481dbe384e211ac7df84ddd18d4ae3d67ef8227e316` | 712 |
| `evidence/openrouter-preflight-forward-capture/lane-c-provenance-live-2026-12-11/response-body.bin` | `976a57958f3ccc470663e70fd1dbe6935042703b27f30f7b4a58cc4e45945b79` | 822 |
| `evidence/openrouter-preflight-forward-capture/lane-c-round5-2026-12-10/metadata.json` | `91541e320ad6a94234b4e9f72290b0fd0313bb5eba039649e45b97b859da40f6` | 713 |
| `evidence/openrouter-preflight-forward-capture/lane-c-round5-2026-12-10/response-body.bin` | `aaad4aea8af4892066ad887a86fbf7af524f8b8cbd793d0809557d0203668ab1` | 3751 |
| `evidence/openrouter-preflight-forward-capture/prompt-round3-2026-12-10/metadata.json` | `df81315e1b6f72c520b36f99ae1b9996a048bf8212845aa8263c1a7054540705` | 712 |
| `evidence/openrouter-preflight-forward-capture/prompt-round3-2026-12-10/response-body.bin` | `9eb510557914ebbfc852b6ddc35ec9f53d077b0f684063d01b1ffb3aaf6d6429` | 822 |
| `evidence/openrouter-preflight-forward-capture/source-manifest.json` | `ec7ba20cddf88809059ce25a4554f1abb3c202b45bf488e0b6755fa32e540ea7` | 3210 |
| `metrics/openrouter-preflight-forward-capture/v0.json` | `c1c23ab5231f83e3e512e7d891a943ddffd6fae86870c578e8b51ede4b3c5555` | 8523 |
