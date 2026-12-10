# Independent reverification edge reduction — final integration addendum

Date: 2026-12-11
Status: consumer evidence integration only; byte pinning, behavioral replay, and internal consistency evidence. Never correctness, semantic equivalence, adequacy, approval, productivity, outcome-quality, or production-acceptance evidence.

## Scope

This addendum integrates the forward OpenRouter preflight raw-byte lane merged in [mumei-audit-consumer-pilot#382](https://github.com/mumei-lang/mumei-audit-consumer-pilot/pull/382) into the consolidated `independent-reverification-edge-reduction` metric. It also regenerates `metrics/consumer-trust-report/v1.json` mechanically because that report pins the edge-reduction metric digest.

No provider call was made for this integration. No historical byte was rewritten or recovered.

## Integrated state

| roadmap edge component | current limited-level state |
| --- | --- |
| exact-executor replay environment, five links | `resolved_at_behavioral_replay_level` in the trust report: 185/185 normalized transcripts replay under the pinned source-rebuild executor and z3 runtime |
| prompt round2 secondary antecedent-vacuity survival raw bytes | new offline replay raw bytes are vendored and digest-pinned for all ten benchmark artifacts; original producer mutation output bytes remain unrecoverable |
| preflight HTTP 200 raw bytes | three later producer-captured HTTP 200 preflight response bodies and metadata files are vendored byte-for-byte and internally digest/identifier consistent |

The forward preflight captures are Lane C round5, prompt round3, and live Lane C provenance validation. They are **producer-captured** bytes. They do not cryptographically establish network authenticity or producer chain of custody, are not per-audit-call wire evidence, and do not resolve whether `request_id` absence is provider non-emission, SDK exposure behavior, or capture-path limitation.

## Why this completes the reduction item only at the stated limited level

The roadmap item is edge **reduction**, not complete erasure of every residual boundary. Its three named technical directions now have digest-pinned reproduction or vendored raw-byte evidence:

1. exact-environment replay procedure and artifacts;
2. prompt-round2 secondary vacuity replay raw bytes;
3. forward preflight HTTP 200 raw bytes.

The earlier consumer-controlled probe returning HTTP 401 remains historical evidence of that attempt. It is not retroactively converted into a successful probe. The reason it no longer blocks the reduction item is narrow: the roadmap wording required preflight HTTP 200 raw bytes to be vendored, and those bytes now exist at forward-capture level. This is not a claim that the original Lane C round4 or prompt-round2 preflights are byte-established; those bytes were never recorded and remain unrecoverable.

Accordingly, the item can be treated as reduced/complete only at this explicit evidence level. It is not full closure, not original-event recovery, and not correctness evidence.

## Exact remaining `not_established` list

The consolidated metric now carries 11 residual items:

1. historical Lane C round4 preflight HTTP 200 response bytes;
2. historical prompt round2 preflight HTTP 200 response bytes;
3. current fresh consumer-controlled OpenRouter HTTP 200 probe — the captured probe returned HTTP 401 `API key expired.`;
4. network authenticity / producer chain-of-custody for vendored forward preflight bytes;
5. per-audit-call wire completeness for audit LLM interactions;
6. `request_id` absence cause — provider non-emission, SDK exposure behavior, or capture-path limitation;
7. original prompt-round2 antecedent-vacuity mutation output bytes and producer table derivation;
8. producer-reported evidence-surviving baseline 0.67/71 as a byte-derived metric;
9. original iteration2 executor byte authenticity;
10. complete original verifier stdout bytes for iteration2 rows;
11. `llm_request_id` generation-to-measurement execution-log chain.

`fully_closed_without_residual_boundary` remains zero in the trust report. The zero current-gap count there means only that the ten enumerated trust-report links are resolved at their explicitly limited post-hoc linkage or behavioral replay levels.

## Validation

Independent validators returned `outcome: verified` with `problems: []` for:

```bash
python3 scripts/validate_independent_reverification_edge_reduction.py \
  . metrics/independent-reverification-edge-reduction/v0.json
python3 scripts/validate_openrouter_preflight_forward_capture.py \
  . metrics/openrouter-preflight-forward-capture/v0.json
python3 scripts/validate_consumer_trust_report_v1.py \
  . metrics/consumer-trust-report/v1.json
```

The edge validator now cross-validates the forward preflight lane instead of merely quoting it: the forward validator must verify, the forward metric and pinlist digests must match exactly, all three statuses must be HTTP 200, aggregate consistency checks must be true, historical unrecoverable-byte boundaries must be preserved, and `request_id` must remain `unresolved_provider_or_capture`.

The same change also closes a nested-pinlist escape in the consolidated edge validator: only the root `CONSUMER_PINLIST.sha256` is excluded from the actual-file inventory, so a nested file with that name is now an error rather than a hidden file.

## Digest pins

| artifact | sha256 | bytes |
| --- | --- | ---: |
| `metrics/independent-reverification-edge-reduction/v0.json` | `f686d9212a1abb8d19f6d48d7b593739cafd414538a5ff8495b30e60191b3b8c` | 21704 |
| `metrics/consumer-trust-report/v1.json` | `f2ba4f648894577b8c27d765713b6a48afb75016b5ec0a72e60eeb006b44f107` | 34686 |
| `metrics/openrouter-preflight-forward-capture/v0.json` | `c1c23ab5231f83e3e512e7d891a943ddffd6fae86870c578e8b51ede4b3c5555` | 8523 |
| `evidence/openrouter-preflight-forward-capture/CONSUMER_PINLIST.sha256` | `ce01a9c74db40c1e9c206f01da4256a85782c4e24edec24bb87c30f531528e77` | 770 |
| `scripts/validate_independent_reverification_edge_reduction.py` | `a752d104acf982d761c93dc39cd1c78ef677c25eb5a079f405b37183ed8f2a2b` | 25849 |
| `scripts/build_consumer_trust_report_v1.py` | `83245e511e5d05c33bdea8cfcbcc8cc8ff45c5bf0c8e48404f241d358d283e10` | 9319 |
| `docs/analysis/2026-12-11-openrouter-preflight-forward-capture-final-state.md` | `9ffe7ec97cd944f4016ed4737d5fe42261acd914c5bc5359b8d89ef7aa7395fe` | 5390 |

The detailed per-capture raw artifact pins are in the forward-capture final-state document and are not repeated here. This addendum derives its integrated figures from the pinned metrics above.

## Boundary

This integration is byte pinning, source-provenance binding, behavioral replay, offline replay, and internal consistency evidence only. It does not establish measurement truth, implementation correctness, extraction quality, semantic equivalence, adequacy, approval, productivity, outcome quality, provider determinism, network authenticity, or production acceptance.
