# Consumer re-check: Lane C LLM-mode specimen audit remeasurement

Date: 2026-12-06. Consumer re-check of `mumei-lang/mumei-demo` merge commit `412032fa06dfaa96e576f85e516040a9f67023ea` (`#748`). This report records independent aggregation over vendored bytes only. It is not measurement truth, implementation correctness, audit adequacy, statistical significance, approval, semantic equivalence, lane reliability, productivity, or outcome-quality evidence.

## Result

| check | consumer result |
|---|---|
| raw artifact digest pins | 17/17 documented sha256 pins match the vendored merge-commit bytes |
| corpus inventory | 21 specimens / 176 catalogued defects; baseline cohort is 16 specimens / 171 defects; post-baseline additions are py-05..08 and ts-04 |
| fresh coverage rows | 16 rows have `generated_at` on 2026-12-06 |
| baseline-cohort measured specimens | 11 measured; go-01, go-03, rs-01, sol-03, ts-03 are not measured and retain stale 2026-11-03 coverage timestamps |
| current symmetric detection | 25/117 = 21.3675% |
| baseline symmetric detection | 6/117 = 5.1282%, independently recomputed from the pre-P0 per-specimen rows after excluding the same five not-measured specimens |
| symmetric ratio | 4.1667×; the corrected “roughly 4×” statement is numerically consistent |
| asymmetric whole-cohort baseline | 12/171 = 7.0175%; the document demotes this to secondary information because the populations differ |
| fresh measured rows including post-baseline specimens | 25/122 = 20.4918% |
| false-alarm comparison | current fixed-variant count is 240 raw unreviewed-conservative alarms; 240/242 fixed-side findings are unreviewed. Baseline 211 is post-adjudication, so the document’s “not comparable as a bare total” caveat is structurally justified |
| finding composition on measured subset | 256 total = 27 defect evidence + 4 reviewed-real + 1 reviewed-false-positive + 224 unreviewed |
| retry/selection disclosure | all 21 specimens have rows in the retry table; exactly the five expected rows are marked `not_measured`; the first-success/no-selection rule is stated. Independent verification is `not_established` because runner retry/invocation logs are not vendored, so attempt counts remain producer-declared |

## Detected evidence-chain issues

1. **Internal completion-count contradiction remains.** The document says “of 21 specimens, 19 completed at least once … 2 never completed”, while its own retry table and results sections record five `not_measured` baseline-cohort specimens. The raw coverage timestamps support the five-not-measured interpretation, not the 19/2 sentence.
2. **Baseline-cohort catalog immutability is qualified.** Comparing merge commit `412032fa…` with baseline-reference commit `d05c3aef…` outside generated audit/review surfaces shows one baseline-cohort non-generated change: `specimens/rust/rs-01-bank-core/DEFECTS.json`. The defect count remains 12, and rs-01 is not measured in the remeasurement, so this does not alter the symmetric 25/117 versus 6/117 recomputation. It does mean the broad statement “planted-defect catalogs unchanged” is not literally true since the baseline reference without qualification.
3. **Attempt counts are disclosure, not independently replayable evidence.** The consumer can check completeness and internal consistency of the table, but cannot confirm retry counts or first-success selection from raw invocation logs because those logs are absent.

## Boundary

The consumer calculation reads committed `coverage.json` rows and the previously pinned pre-P0 summary rows. It does not execute the LLM audits, regenerate extraction output, verify certificates, inspect model behavior, or establish correctness/adequacy. The numerical agreement means the producer’s headline arithmetic is reproducible from committed rows; it does not validate the measurement process itself.
