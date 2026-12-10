# Independent reverification edge reduction: exact replay environment, preflight bytes, prompt-round2 vacuity, domain-lint baseline

Date: 2026-12-10
Status: consumer evidence lane; behavioral and byte evidence only. This document does not claim measurement truth, implementation correctness, semantic equivalence, adequacy, approval, productivity, or outcome quality.

## Scope and outcome

This lane reduces the independent-reverification gaps left after the v0.7.4 measurement series, without fabricating unavailable historical evidence.

| item | outcome |
| --- | --- |
| iteration2 exact-executor replay environment, five lanes | **new behavioral replay established**: 185/185 measured rows replay with exact normalized transcripts under a pinned source-rebuild executor and pinned z3 runtime |
| Lane C round4 / prompt round2 preflight HTTP 200 | **not established, historically or freshly**: historical response bytes were never recorded; a new raw-response probe returned HTTP 401 because the configured API key is expired |
| prompt round2 secondary antecedent-vacuity survival | **new offline replay raw bytes vendored** for all 10 benchmark artifacts; the producer table is not reproduced and remains byte-unestablished |
| evidence-surviving baseline 0.67/71 | **boundary changed**: input bytes, raw rows and the pinned presence-rule baseline 0/71 are byte-established; producer-reported 0.67/71 is not reproduced and remains byte-unestablished |

`llm_request_id` and the generation-to-measurement execution-log chain remain outside this lane and unrecovered.

## 1. Exact-executor replay environment — five links

### Environment contract

The replay harness is `scripts/replay_iteration2_exact_environment.py` (sha256 `64caa13eabafbb1c282b012cd053b0020b4f7fcd400d44dd11e8157204e6ea42`). It uses:

- executor source commit `edc25008959581e34374a82fdf92a053106488ad` (`mumei-lang/mumei`);
- observed consumer rebuild sha256 `152eff866d129c284bd147221274702a4c7cb5e476768298d11e9f0774d5ffe0`, 320,459,456 bytes;
- original executor pin sha256 `b2bc9b01808087994dac7b1642237d6a32d21aa291e4bfaabb4ce01c9f5bfe7f`, 320,588,664 bytes — **bytes unavailable, byte identity not established**;
- z3 `libz3.so.4` sha256 `a39c876972b15a059ebe005885e7cc419951cf17ce41a615585ce097cc2c1aa4`, 34,519,280 bytes;
- invocation `mumei verify --json case.mm` in a fresh temporary directory with `PATH=/usr/bin:/bin`, `LD_LIBRARY_PATH=<pinned z3 lib directory>`, timeout 120 seconds;
- producer port bytes read from `mumei-lang/mumei-demo` commit `ce11fbd907d7acdff480e86648bf0defcbba9440` and checked against the source-port digests recorded in row evidence before substitution.

The comparison is the normalized transcript stored in row evidence: outcome, status, error diagnostics after recorded truncation, budget and failure kind. Complete original stdout bytes were never stored and are not reconstructed.

### Results

| lane | rows verified | artifact sha256 | bytes |
| --- | ---: | --- | ---: |
| round4 | 34/34 | `7e4d33f76a679e164772b7873aa31280be982c4fe8767bd72b1bb18030581bd3` | 26,820 |
| round5 | 31/31 | `a1f419ec1a28f4464663872ba4fabc5beabf3eb9ed3dc2980ba0a7018dd1c340` | 24,588 |
| round6 | 31/31 | `dbc6141f164d6fa02a35bc9fa939c3317c8e41f656fc771b32b31bdd42bc4817` | 24,584 |
| round7 naturalistic | 60/60 | `d3b40cb9680e519957e8b14331c48fdcf09e1227b52a1d174f1ebac272cc639f` | 46,179 |
| round7 protection | 29/29 | `e034408965d611fe3caef8ed39ebbc69199e731bad04e3cbbe1262ff4f25986b` | 23,099 |
| **total** | **185/185** | summary `cc2e2aaaccc7b04dedf0c4a5684e118386ba9b0910d15f44ac75145f00407c4a` | 812 |

Every row in the five artifacts has matching source-port digest, rendered-substitution digest, z3 version `4.14.1.0`, and normalized transcript. This establishes normalized-transcript behavioral replay under the rebuilt environment. It does **not** establish original executor byte authenticity: the rebuilt executor digest differs from the original pin and the original bytes are unavailable.

### Reproduction commands

Run from a machine with LLVM 17, Rust, and the pinned z3 release. The z3 bytes must digest-match before use; the official `Z3Prover/z3` `z3-4.14.1-x64-glibc-2.35.zip` member `bin/libz3.so` is the producer-documented source.

```bash
git clone https://github.com/mumei-lang/mumei.git
git clone https://github.com/mumei-lang/mumei-demo.git
git clone https://github.com/mumei-lang/mumei-audit-consumer-pilot.git
cd mumei && git checkout edc25008959581e34374a82fdf92a053106488ad
LLVM_SYS_170_PREFIX=/usr/lib/llvm-17 \
LIBCLANG_PATH=/usr/lib/x86_64-linux-gnu \
CARGO_TARGET_DIR="$PWD/target-replay" \
cargo build --bin mumei
cd ../mumei-demo && git checkout ce11fbd907d7acdff480e86648bf0defcbba9440
bash scripts/fetch_z3_runtime.sh /tmp/z3-runtime
sha256sum /tmp/z3-runtime/lib/libz3.so.4
# must print a39c876972b15a059ebe005885e7cc419951cf17ce41a615585ce097cc2c1aa4
cd ../mumei-audit-consumer-pilot
python3 scripts/replay_iteration2_exact_environment.py \
  --repo "$PWD" \
  --demo-repo ../mumei-demo \
  --executor ../mumei/target-replay/debug/mumei \
  --z3-lib /tmp/z3-runtime/lib/libz3.so.4 \
  --output-dir /tmp/iteration2-exact-environment-replay \
  --workers 8
sha256sum /tmp/iteration2-exact-environment-replay/*.json
python3 scripts/validate_independent_reverification_edge_reduction.py \
  "$PWD" metrics/independent-reverification-edge-reduction/v0.json
```

Executor binary digests are build-environment-sensitive; byte identity of the rebuilt binary is not part of the claim. The evidence claim is the pinned input/environment contract plus normalized-transcript equality.

## 2. Lane C round4 / prompt round2 preflight HTTP 200

The historical preflights remain producer-reported only. The Lane C round4 pre-registration explicitly says the response was not recorded beyond the status code; prompt round2 likewise has only the report statement. No historical response bytes exist to recover.

A new raw-response-body probe was captured with `scripts/capture_openrouter_preflight.py` using the configured organization OpenRouter key. It does not establish HTTP 200:

| artifact | sha256 | bytes | result |
| --- | --- | ---: | --- |
| `request-body.json` | `62ba8b66f943565f6c25c0a027b1da60bb835b4c7e023e988489b0eebc7199e2` | 111 | model `openai/gpt-6-luna`, temperature 0 |
| `response-body.bin` | `974194a4844daee103f1eb9c501cd130978252ca65ea74742abd314142b8563a` | 167 | HTTP 401, `API key expired.` |
| `metadata.json` | `57e49e600e0b507b7ec777218cc3cd42862a9a2f8bdcdfa2cb198f35e1643e9b` | 2,334 | status/headers/digest binding; credential-like headers omitted |

Reproduction with a valid key bound only for the command:

```bash
OPENAI_API_KEY=<valid-openrouter-key> \
python3 scripts/capture_openrouter_preflight.py \
  --output-dir /tmp/openrouter-preflight-capture
sha256sum /tmp/openrouter-preflight-capture/*
python3 -m json.tool /tmp/openrouter-preflight-capture/metadata.json
```

Even a future HTTP 200 capture would establish only the new probe. It cannot retroactively byte-establish the historical Lane C round4 or prompt round2 preflights.

## 3. Prompt round2 secondary antecedent-vacuity survival

The original prompt-round2 mutation output bytes were not vendored and remain unrecoverable. New offline replay was executed against the ten digest-pinned prompt-round2 benchmark artifacts using consumer-controlled orchestration and environment selection but the unchanged producer mutation machinery, the pinned executor rebuild, and pinned z3 runtime. The generated raw outputs are now vendored under `evidence/prompt-round2-antecedent-vacuity-recheck/raw/` and byte-pinned.

A determinism control reran the pinned replication round3-armB input and produced bytes identical to the historical vendored replication artifact: sha256 `0e53436a1fd3c09dfb3861efed2e7e69602d67fac3de3135cefcec3c007c0231`, 29,279 bytes. This is one-control evidence for offline-runner output stability; it does not prove mutation-operator correctness or completeness.

The replay environment inventory is `evidence/prompt-round2-antecedent-vacuity-recheck/replay-environment.json`, sha256 `e77ce73031f9127a301cd21ce32c27d5168f98509e4b7e0f57361dce7498db57`, 2,330 bytes: executor source/input pins, z3 pin, mutation machinery script pin, limits, and all ten benchmark input pins. Operator correctness and mutation completeness remain explicitly `not_established`.

| artifact | sha256 | bytes | replay survived/killed/invalid | producer-reported survived/killed |
| --- | --- | ---: | ---: | ---: |
| round1-armA | `5112f0aad237fcea834406f60b0c8c6981b1e872d4fe1cf1cbb2da6a55c9b0fb` | 32,804 | 3/21/13 | 2/18 |
| round1-armB | `0e8f19a8ae5d433a35d10811cb3e707302c1517def8beeab475de290e4c522a9` | 27,054 | 4/16/3 | 3/13 |
| round2-armA | `5dc86ddb0ba4b274506570a6a16f213bc1868d1bc4e4d7314fe74001c4072516` | 33,527 | 4/17/4 | 4/17 |
| round2-armB | `c34fb7448517baab544df0c4d9e23889ccaf352ba07472838ffbd1ec9f897a3b` | 25,613 | 2/10/5 | 2/9 |
| round3-armA | `a3754c2c448c0e3c539f158147b03f87a679e5f673d0f5dd1fe7c1a25bb3352f` | 27,445 | 3/11/4 | 2/8 |
| round3-armB | `9e23ccda54414474512b963d3844fa198002b8860437ff58b3f7d62850132173` | 22,248 | 2/12/1 | 2/12 |
| round4-armA | `3d068b89688f5e9bbaa804b052cbd31cc4966fa2d2da74f7bcf37a1e5bc8ac7c` | 31,497 | 5/15/7 | 5/15 |
| round4-armB | `de07049947a07c3ab1bf5665e75ae48455c6edb0001af20177222f803606bc16` | 26,185 | 3/11/10 | 3/10 |
| round5-armA | `a6dd3f9214fd9916ab63ba30954e5a1da525e7abdab9eec10d3d71cf17d8e28c` | 32,220 | 3/15/6 | 2/12 |
| round5-armB | `022e4b2cad596e1005c7c786ee2834b62e94c88261f7dd6b3fdec3e3eece998a` | 26,973 | 5/12/3 | 4/9 |
| **total** | — | — | **A 18/79/34; B 16/61/22** | **A 15/70; B 14/53** |

Every generated artifact binds back to the correct prompt-round2 benchmark digest, has schema `mumei-demo.negative-domain-mutation-sensitivity/v0`, status `measured`, `report_only: true`, cap 24 mutants per case, timeout 30 seconds, and 8 parallel workers.

The new replay therefore **does not reproduce** the producer-reported table. Because the original mutation output bytes are absent, the historical table remains not byte-established. The vendored replay is replacement evidence about the pinned benchmark inputs under the pinned reconstruction, not proof of what the producer originally observed.

Reproduction commands:

```bash
cd mumei-demo && git checkout ce11fbd907d7acdff480e86648bf0defcbba9440
mkdir -p /tmp/prompt-round2-vacuity
for f in ../mumei-audit-consumer-pilot/evidence/prompt-round2-recheck/producer/artifacts/round*.json; do
  n="$(basename "$f")"
  LD_LIBRARY_PATH=/tmp/z3-runtime/lib \
  python3 scripts/measure_negative_domain_mutation.py \
    --results "$f" \
    --mumei-bin ../mumei/target-replay/debug/mumei \
    --timeout 30 \
    --output "/tmp/prompt-round2-vacuity/$n" >/dev/null
done
sha256sum /tmp/prompt-round2-vacuity/*.json
python3 ../mumei-audit-consumer-pilot/scripts/validate_independent_reverification_edge_reduction.py \
  ../mumei-audit-consumer-pilot \
  ../mumei-audit-consumer-pilot/metrics/independent-reverification-edge-reduction/v0.json
```

## 4. Evidence-surviving baseline 0.67/71

The correction log said the input artifact had been overwritten and continuity could not be established. Git history preserves the byte artifact producer documentation pins as the secondary-metric derivation input. The artifact at `mumei-demo` commit `2c19af7eb969aa699906bf5dfb838b715a3956ec`, path `proofs/results/llm-contract-openai__gpt-6-luna.json`, git blob `452c3793f40c09b6eca7a7d3b5c580cea188dbb6`, has sha256 `4a1ab7f39ea0e8632dc61d8da00d24af6eb6296dca34f6be2d1b8654355fbd50` and 417,201 bytes. It is vendored byte-for-byte at `evidence/domain-lint-baseline-recheck/llm-contract-openai__gpt-6-luna.measurement-input.json`.

Independent recomputation with `scripts/recompute_domain_lint_baseline.py` gives:

| round | raw false acceptance | rows with any domain evidence | presence-based survivors |
| --- | ---: | ---: | ---: |
| 1 | 4/71 — PY03-D05, SOL03-D02, TS03-D05, TS03-D09 | 4 | 0 |
| 2 | 4/71 — PY04-D10, RS01-D12, TS03-D05, TS03-D09 | 4 | 0 |
| 3 | 3/71 — PY03-D05, PY04-D10, TS03-D09 | 3 | 0 |

Raw mean: 3.6666666666666665/71. Presence-based survivor mean: 0/71. The producer-reported evidence-surviving baseline was 0.67/71 with survivors RS01-D12 and PY04-D10.

The decisive point is the pinned secondary-metric rule in `2026-12-06-domain-shrinking-evidence-lint.md`: consumer-rejectable false acceptance is the count of buggy-proven rows **flagged by domain evidence**. Under that rule, all 11 raw false-acceptance rows are flagged, so the byte-recomputed evidence-surviving baseline is **0/71**, not 0.67/71. The remeasurement report's 0/1/1 counts use an additional relevance/adequacy judgment that is not byte-pinned: both reported survivor rows have visible syntactic lint rows in the recomputation (RS01-D12 has a `domain_shrinking_precondition` row, and PY04-D10 has a `guarded_ensures_exclusion` row). Therefore producer-reported 0.67/71 remains `not_established`, while the pinned-rule syntactic baseline 0/71 is now byte-established as syntactic evidence only. The circularity caveat from #746 remains operative: this is coverage of the known population, not predictive power.

Producer-document bytes vendored for this binding:

| artifact | sha256 | bytes |
| --- | --- | ---: |
| `producer-domain-shrinking-evidence-lint.md` | `e791e0319f2a2d38749ba7a9faac2fc0c143e8e505a5fc13d5bbe8273212d074` | 3,993 |
| `producer-domain-lint-remeasurement.md` | `eb78fbb76ac034aa2c579dad0b1fab6bd97d75d7a3047863aecf86ec26828ab6` | 2,414 |
| `producer-correction-log.md` | `dd7191f657dbfed19ecaf61e3896e65dab41ee007ead09fac5b36f3587c4ef99` | 4,511 |

Reproduction commands:

```bash
cd mumei-demo
git show 2c19af7eb969aa699906bf5dfb838b715a3956ec:proofs/results/llm-contract-openai__gpt-6-luna.json \
  | sha256sum
# must print 4a1ab7f39ea0e8632dc61d8da00d24af6eb6296dca34f6be2d1b8654355fbd50
cd ../mumei-audit-consumer-pilot
python3 scripts/recompute_domain_lint_baseline.py \
  evidence/domain-lint-baseline-recheck/llm-contract-openai__gpt-6-luna.measurement-input.json \
  --output /tmp/domain-lint-baseline-v0.json
sha256sum evidence/domain-lint-baseline-recheck/llm-contract-openai__gpt-6-luna.measurement-input.json \
  /tmp/domain-lint-baseline-v0.json
python3 scripts/validate_independent_reverification_edge_reduction.py \
  "$PWD" metrics/independent-reverification-edge-reduction/v0.json
```

## Exact remaining `not_established` list

1. Historical Lane C round4 preflight HTTP 200 response bytes — never recorded.
2. Historical prompt round2 preflight HTTP 200 response bytes — never recorded.
3. Current fresh OpenRouter HTTP 200 probe — captured probe returned HTTP 401 `API key expired.`
4. Original prompt-round2 antecedent-vacuity mutation output bytes and the derivation of producer-reported totals A 15/70 and B 14/53.
5. Producer-reported evidence-surviving baseline 0.67/71 as a byte-derived metric — input bytes recovered and pinned-rule baseline 0/71 recomputed, but the 0.67/71 relevance judgment is undocumented and not reproduced.
6. Original iteration2 executor byte authenticity — original bytes unavailable; rebuilt executor digest differs from the original pin.
7. Complete original verifier stdout bytes for iteration2 rows — only normalized transcripts survive.
8. `llm_request_id` generation-to-measurement execution-log chain — unrecovered.
9. Mutation-operator implementation correctness, mutation completeness, semantic equivalence, correctness, adequacy, approval, productivity and outcome quality — outside this evidence boundary by construction.

## Validation

The consolidated consumer validation is:

```bash
python3 scripts/validate_independent_reverification_edge_reduction.py \
  "$PWD" metrics/independent-reverification-edge-reduction/v0.json
```

Expected outcome at this revision: `verified` for byte pinning, artifact binding and recomputation. That validation outcome is not a correctness verdict; it means the vendored evidence and the stated boundaries are internally consistent.
