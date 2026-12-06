# Consumer re-check: `llm-contract` remeasurement

Date: 2026-12-06. Consumer re-check of `mumei-lang/mumei-demo` commit `a231a5c1b8afb6e4586b5f3cda07e4998772f24e` (`#743`). This report records independent aggregation over vendored raw rows only. It is not measurement truth, correctness, approval, statistical significance, or outcome-quality evidence.

## Result

| check | consumer result |
|---|---|
| raw byte digest validation | verified for six vendored artifacts; no digest drift |
| current false acceptance | `[4,4,3]`, mean `3.6666666666666665/71` |
| baseline false acceptance | `[5,4,4]`, mean `4.333333333333333/71` |
| analysis-doc comparison | numerically consistent with `4 / 4 / 3 (mean 3.67)` versus `5 / 4 / 4 (mean 4.33)` |
| RS01-D12 | baseline outcomes `[inconclusive,inconclusive,inconclusive]`; current outcomes `[inconclusive,proven,inconclusive]`; frequency `1/3` |
| reference `mumei` arm | one run, 71 cases; every buggy outcome `refuted`, every fixed outcome `proven` |
| `mumei-llm` rows | 213 rows across three 71-case runs |
| verifier identity | all three arm files record mumei 0.7.3 commit `fb5b4652fe9f80d6159bcbdb1fe71e654f8c31b3`, dirty false |
| `--check 0 problems` | not independently executed; consumer re-check does not execute producer harness |
| analysis-doc artifact digest pin | absent: the analysis document does not state a sha256 for the raw result artifact, so doc-to-artifact digest comparison is `not_established` |

The producer headline numbers are independently reproducible from raw rows. The RS01-D12 “cannot separate regression from sampling variance at 3 runs” statement is consistent with the observed frequency data: it is absent as a proof outcome in baseline and appears once in the current run set. This validates the frequency claim only, not the causal interpretation.

## Boundary

The consumer calculation treats `buggy.outcome == "proven"` as false acceptance, matching the producer outcome taxonomy. It does not execute the benchmark, regenerate LLM outputs, verify certificates, or establish semantic correctness. The absence of an explicit raw-artifact digest in the analysis document is an evidence-chain limitation, not a detected result mismatch.
