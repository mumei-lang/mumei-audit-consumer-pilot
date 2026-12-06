# Round-6 byte-copy machine-pin backfill

Date: 2026-12-06
Status: consumer-owned structural backfill; no new measurement

## Result

Round-6 byte-copy rate can be machine-pinned from vendored bytes. The independent consumer recomputation covers all 31 measured rows and finds 1 byte-copy row (`TS03-D09/run2`), rate 1/31. The longitudinal noise metric is therefore updated from `not_established` to `established` for this narrow byte-expression signal.

## Method boundary

The comparison is deliberately narrow: for each measured report row, the validator resolves the report-pinned candidate bytes and the generation-prompt bytes, recomputes both file digests, parses the prompt `CASE_METADATA_JSON` block, checks row/function identity, and compares the decoded candidate `ensures` expression bytes with the prompt-supplied input `ensures` expression bytes. This is byte-expression identity only. It does not compare whole candidate files, does not infer whitespace/renaming/semantic-copy tiers, and does not claim copy intent, correctness, semantic equivalence, measurement truth, defect presence, approval, or outcome quality.

## Why this was previously `not_established`

The earlier noise metric had no machine-checked linkage from report rows to both candidate bytes and prompt-supplied baseline expression bytes. The vendored evidence did contain both sides, but the pin/computation artifact did not. This backfill adds that missing linkage without rewriting historical evidence.
