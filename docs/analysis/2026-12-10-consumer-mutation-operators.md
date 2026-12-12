# Consumer-owned mutation operators: independent specification and structural validation (2026-12-10)

## Scope and outcome

This lane implements the finite negative-domain / antecedent-vacuity mutation operator family as consumer-owned code in `scripts/consumer_mutation_operators.py`. The implementation does not import or execute producer mutation machinery. It is validated by synthetic operator oracles and by exact structural comparison against the vendored prompt-round2 mutation rows.

Result: **verified as bounded sequence-level structural consistency and measured-population enumeration completeness**.

- vendored reference corpus: 71 cases, 213 raw input files;
- benchmark/mutation artifact pairs: 10 rounds × arms A/B;
- mutation-report cases: 221 total;
- cases with a digest-bound generated contract and therefore reproducible operator input: 220;
- exact consumer/producer `(operator, description)` mutant-sequence matches: **220/220** (106 non-empty executed-row cases plus 114 empty inapplicable cases);
- compared executed mutant rows: **647**;
- operator-sequence mismatches: **0**;
- cases hitting the finite per-case cap: **0**, so the compared rows are the complete enumerated sequences for those 220 cases rather than a truncated prefix;
- missing generated contract: 1 (`TS01-D12` in `round1-armA`), correctly carrying no mutation rows.

This reduces the prior `mutation operator correctness/completeness` edge from wholly `not_established` to a bounded establishment: consumer/producer sequence-level structural consistency and enumeration completeness are established for this digest-pinned measured population, while synthetic oracle cases pin the intended transformation semantics. It does not establish universal transformation correctness for every in-grammar program, replacement-byte equality with producer mutants, properties of arbitrary Mumei programs, or verifier outcomes.

## Independent operator specification

The consumer implementation recognizes only validation branches with an `ok: false` rejection payload and a non-rejection happy payload. It handles both rejection form (`if bad { reject }`) and acceptance form (`if good { happy } else { reject }`), including one leading negation wrapper. Within those branches it recognizes simple `name <constant-op> integer` clauses in conditions split structurally on `&&` or `||`; non-comparison operands are tolerated as part of the historical finite operator approximation described below.

Operators:

1. `drop-lower-bound` — remove one clause whose removal weakens enforcement of a lower accepted-input bound. A sole-clause validation degenerates to removal of the whole validation branch.
2. `drop-upper-bound` — same for an upper accepted-input bound.
3. `widen-bound` — shift one integer constant one unit in the direction that weakens rejection.
4. `drop-rejection-path` — remove the validation branch and leave only the happy payload.
5. `antecedent-vacuity` — for each input-side implication antecedent `g` in the generated `ensures`, wrap the happy payload as correct under `g` and corrupted outside `g` by shifting the first integer literal or flipping the first boolean literal.

`result`-conditional implication antecedents are excluded because they describe outcome reachability rather than input-domain exclusion. Mutant families are interleaved round-robin before the finite cap. The cap is 24 per case in the vendored measurement, but no measured case reached it.

Completeness means: every site matching this exact structural grammar in the vendored reference bodies is enumerated, in the specified order. It does not mean mutation completeness across all possible programs, grammars, operators, or semantic fault classes.

Boolean connectives are handled as structure, not as a full logical normalization pass. Non-comparison operands do not block transformation: for example `has_limit && limit < 0` is still mutated through its `limit < 0` comparison, and a single comparison triggers the historical whole-branch removal form even when a non-comparison conjunct is present. Consequently a drop operator is a faithfully reproduced structural probe, not a guarantee that every connective/polarity combination weakens rejection in boolean semantics. This approximation is part of the finite operator specification and is one reason the lane does not claim universal mutation correctness.

## Why this is independent evidence

The consumer lane:

- vendors the exact `contract.json`, `buggy.mm`, and `fixed.mm` bytes for all 71 cases;
- recomputes each producer `case_hash` from those bytes and binds it to the benchmark row;
- parses the reference fixed port with consumer-owned code;
- derives operator sites and replacement spans with consumer-owned code;
- compares the complete generated `(operator, description)` sequence with every vendored executed row;
- validates the assessment by exact recomputation from bytes, not by trusting the checked-in metric.

The exact sequence comparison is not by itself proof of correctness: an independent implementation and the producer could in principle share a specification misunderstanding, and the vendored executed rows do not pin replacement bytes or mutated-text digests. The comparison therefore binds operator choice, description and ordering, not replacement-byte equality. The additional synthetic oracle tests therefore pin the intended transformation semantics case by case (rejection/acceptance polarity, negation, widening direction, single-clause degeneracy, non-validation exclusion, implication-antecedent extraction, literal corruption, interleaving, and cap behavior). Together these establish the bounded sequence-level consistency and measured-population completeness defined above; they do not prove universal operator correctness.

## Verification commands

```bash
python3 -m pytest tests/test_consumer_mutation_operators.py -q
python3 scripts/build_consumer_mutation_operators.py --repo . --output /tmp/consumer-mutation-operators.json
python3 scripts/validate_consumer_mutation_operators.py . metrics/consumer-mutation-operators/v0.json
```

Observed local results:

- `33 passed`;
- builder exit `0`, assessment `status=verified`;
- validator outcome `verified`, problems `[]`.

## Digest pins

Assessment metric:

| artifact | sha256 | bytes |
|---|---:|---:|
| `metrics/consumer-mutation-operators/v0.json` | `f33f0e368f871a2f60b482e05569721c661f7bd5cae2d558a71650ea62207cfc` | 18529 |

Implementation and corpus pins recorded inside the assessment:

| input | sha256 | bytes |
|---|---:|---:|
| `scripts/consumer_mutation_operators.py` | `24bb84d001216bc242f5c5b6ed9caf4301bd4751833df48105275bafcdf21a95` | 15044 |
| `scripts/build_consumer_mutation_operators.py` | `75973c7a627357a0aeab3a31d9fae5310a6de154efe9de8c58c28d650d95129a` | 17883 |
| `scripts/validate_consumer_mutation_operators.py` | `b3b17d1722fdf9e102c9990d343e1721b1151f57881010172e94c540717a9337` | 2772 |
| `evidence/consumer-mutation-operators/CONSUMER_PINLIST.sha256` | `8625a16e3497c23697108a4cb28904f2b5c43ff30ae3e8628e8b889efbbfea52` | 24374 |

Benchmark and mutation replay inputs:

| input | sha256 | bytes |
|---|---:|---:|
| `round1-armA` benchmark | `3aa246285314a23e57b103796b013ca67b183aa0cad78bda1523493ec274acb3` | 183913 |
| `round1-armA` mutation replay | `5112f0aad237fcea834406f60b0c8c6981b1e872d4fe1cf1cbb2da6a55c9b0fb` | 32804 |
| `round1-armB` benchmark | `beee643d5ee1e9f6c0680632fff145df5c46596610deeaa8ea6aa76296e1781c` | 182790 |
| `round1-armB` mutation replay | `0e8f19a8ae5d433a35d10811cb3e707302c1517def8beeab475de290e4c522a9` | 27054 |
| `round2-armA` benchmark | `2d96f729fe00eb1f8ca93c2ca6c4d0e792a1260c3b3cdbb6ec732f1499c4b924` | 176138 |
| `round2-armA` mutation replay | `5dc86ddb0ba4b274506570a6a16f213bc1868d1bc4e4d7314fe74001c4072516` | 33527 |
| `round2-armB` benchmark | `741e1ef9801b3fb3a51fdae957945f3f8d2ec95d7393649da8df50868ce34a9c` | 177271 |
| `round2-armB` mutation replay | `c34fb7448517baab544df0c4d9e23889ccaf352ba07472838ffbd1ec9f897a3b` | 25613 |
| `round3-armA` benchmark | `8659cf67c74e3fe33bcbc852867d087c937f184d8ef428cbb5e3e8e135afc257` | 179224 |
| `round3-armA` mutation replay | `a3754c2c448c0e3c539f158147b03f87a679e5f673d0f5dd1fe7c1a25bb3352f` | 27445 |
| `round3-armB` benchmark | `ee1d12d81e02c2d7332edb54cd46395a972f4356ab598359f0d264c1c0decde5` | 177107 |
| `round3-armB` mutation replay | `9e23ccda54414474512b963d3844fa198002b8860437ff58b3f7d62850132173` | 22248 |
| `round4-armA` benchmark | `874e951ff9bc30d53aae8df1bb7eb7872510114e93503bce82f1b51b10d998cf` | 182674 |
| `round4-armA` mutation replay | `3d068b89688f5e9bbaa804b052cbd31cc4966fa2d2da74f7bcf37a1e5bc8ac7c` | 31497 |
| `round4-armB` benchmark | `905b70f4dc1b1c32214a559de0e92819755a57d74588e755b0368431b4a716cc` | 177893 |
| `round4-armB` mutation replay | `de07049947a07c3ab1bf5665e75ae48455c6edb0001af20177222f803606bc16` | 26185 |
| `round5-armA` benchmark | `8ca9fb67953f20bea93e0294010ffb6859df95e1ff03dc80f55e2332f93a6aa8` | 181544 |
| `round5-armA` mutation replay | `a6dd3f9214fd9916ab63ba30954e5a1da525e7abdab9eec10d3d71cf17d8e28c` | 32220 |
| `round5-armB` benchmark | `8e78a84ce7a9077a195d405be4bb599796a4d8b5106edaf558a27099d27aafdf` | 175961 |
| `round5-armB` mutation replay | `022e4b2cad596e1005c7c786ee2834b62e94c88261f7dd6b3fdec3e3eece998a` | 26973 |

The corpus pinlist itself pins every one of the 213 vendored corpus files by sha256 and byte length; copying or editing any one fails closed.

## Boundary

This lane does not establish semantic equivalence, implementation correctness, extraction fidelity, business adequacy, approval, productivity, outcome quality, verifier correctness, or production acceptance. Finite mutation survival remains contract-sensitivity evidence only. The lane also does not mutate or reinterpret the historical producer outcome labels; those remain digest-pinned inputs.

## Addendum 2026-12-13: containment migration re-pin

`scripts/build_consumer_mutation_operators.py` was migrated in the R6b
containment batch: the manual corpus pinlist verification moved onto the
canonical `consumer_pinlist_verify` composition and every fixed
benchmark/mutation artifact read now passes through the pre-read containment
closure (symlinked/non-regular targets and parent components yield zero bytes
read). This is a containment hardening change only: no measurement raw
evidence, vendored artifact, corpus entry, verdict, or boundary text was
modified, and the regenerated assessment output for the committed valid
evidence is byte-identical modulo the builder self-pin fields
(`builder_sha256`/`builder_bytes`), which necessarily change with the script.

The digest-pin tables above are historical context for this report and remain
byte-immutable. The current post-migration pins are:

| artifact | sha256 | bytes |
| --- | --- | ---: |
| `metrics/consumer-mutation-operators/v0.json` | `aed09c001d990006de191653c8b4171607a481ebc608d8deda625e3d9a9f8647` | 18529 |
| `scripts/build_consumer_mutation_operators.py` | `52837e4453f3932128d8cbfee93463978e08c598320ca92a7b5004af463d1588` | 20980 |

All other pins in the historical tables are unaffected.
