# Lane C round 4 consumer recheck

Date: 2026-12-06. Consumer-pilot independently rechecks the merged mumei-demo#792 Lane C round-4 evidence from vendored bytes. This is byte pinning, completion accounting, cohort aggregation, extraction accounting and disclosure-consistency validation only. It is not Lane C measurement truth, implementation correctness, audit adequacy, statistical significance, approval, semantic equivalence, lane reliability, productivity, or outcome-quality evidence.

## Result

`scripts/validate_lane_c_round4_recheck.py` returns `verified` for `metrics/lane-c-round4-recheck/v0.json`. The producer manifest has 160 entries and all vendored round-4 artifact, invocation, `run.json`, and `summary.json` bytes match. The consumer pinlist has 223 entries, including the 58 comparison-input coverage files, the round-4 evidence, the operator-rule comment, the pre-registration, and the canonical merge patch.

## Independently recomputed findings

- Completion: 21/21 specimens measured, 21 total attempts, 0 failed invocations, all first attempts successful, 21/21 stderr logs empty.
- LLM invocation evidence: 37/37 audit reports have LLM calls; total 169 calls, minimum 2 and maximum 9 per report. The per-report planted/fixed call-count map is byte-recomputed and pinned in the metric.
- Primary symmetric comparison R: round 2 `45/176`, round 4 `43/176`; 16 specimens have exactly the same detected IDs and five differ (`GO01-D03` and `SOL02-D04` gained; `PY04-D10`, `TS01-D07`, `TS03-D03`, `TS03-D04` lost).
- Other cohorts: baseline-vs-round4 B `12/171 → 43/171`; round1-vs-round4 C' `25/122 → 24/122`; former-not-measured A `6/54 → 19/54`; whole round-4 corpus `43/176`.
- Extraction: planted 14 `full_success` / 7 `partial`; fixed 10 `full_success` / 6 `partial`; combined 44 extraction gaps, all `garbled_comparison_operators` with action `clause_not_extracted`; 14 partial files are `unverifiable`.
- Fixed-variant false-alarm accounting: runner post-review counts are R/B 423, C' 239, A 184; unfiltered non-code finding counts are R/B 426, C' 241, A 185. Three fixed findings are reviewed `real`. This confirms the report's disclosed `-3` adjustment arithmetic, not a counterfactual claim about what an unreviewed rerun would have produced.
- Operator void rule: the GitHub comment byte record is timestamped `2026-12-06T13:51:18Z`, before the run start `2026-12-06T13:51:24Z`, and states that provider errors or missing LLM calls void the whole round. The vendored invocation records contain no failed attempt and every audit report contains LLM calls, so the rule did not trigger in the recorded bytes.
- Producer `summary.json`: all 21 per-specimen rows exactly match independently recomputed completion, round-4 count, false-alarm, and extraction fields.
- Preflight: the report states HTTP 200 at `2026-12-06T13:51:23Z`. The pre-registration says the response is not recorded beyond the status code, so this remains `producer_reported_not_independently_byte_established`; the consumer does not convert it into byte-established evidence.
- Deviation: the report discloses that committed finding reviews were applied despite the pre-registration saying findings stay raw. Detection counts are unaffected in the report; the consumer verifies the arithmetic and disclosure, not the counterfactual rerun claim.
- Provider-key-prefix scan over vendored producer evidence found zero `sk-or-` byte occurrences.

## Producer patch digest

`patch_digest_input = git diff --binary --full-index dfafcf3fbb736d58081aafc60963f59e5b5b0e92^1 dfafcf3fbb736d58081aafc60963f59e5b5b0e92`

- merge commit: `dfafcf3fbb736d58081aafc60963f59e5b5b0e92`
- parent: `5dddd17b5624ffbc72df2d523c5e34f2150930fc`
- patch sha256: `4dc283a4b87470ebdce8183135f801e3d6b01bfa6c5b0f183c5b865e4b9c2f97`
- bytes: 4535228
- git blob sha: `5811536c1de85f391f01131c5fab33dfacbb9661`

## Digest pins

| artifact | sha256 | bytes |
|---|---|---:|
| `metrics/lane-c-round4-recheck/v0.json` | `317253a124d1873674ca39a4888bc3258df56f73b5560a7af345836eec9d8a37` | 12924 |
| `scripts/validate_lane_c_round4_recheck.py` | `f9e5bd0654668a4e8e566492307712ce6f759130ce33cd9d4d8c0640e0580a0c` | 20891 |
| `evidence/lane-c-round4-recheck/demo-792.patch` | `4dc283a4b87470ebdce8183135f801e3d6b01bfa6c5b0f183c5b865e4b9c2f97` | 4535228 |
| `evidence/lane-c-round4-recheck/producer/core/MANIFEST.sha256` | `558f97aee9623ab0b03f4a950c3688062ecd63d821ae0605a7842c890aa3fbda` | 21136 |
| `evidence/lane-c-round4-recheck/producer/core/summary.json` | `a023b2283dd1b9ab18dc0f2ab70d9207090a8e8b7e0ca02f8dbf6ed0296433e1` | 52401 |
| `evidence/lane-c-round4-recheck/producer/core/run.json` | `925c028d96156854db0718e233fa0132ae5a3c2aa215bbfeb6c4a2f0037621cd` | 2130 |
| `evidence/lane-c-round4-recheck/producer/core/2026-12-06-lane-c-round4-remeasurement.md` | `3c22e3be641f6f5e0bdf9224a8d6ca27c880374338a9fa78d08047bd8a4c4d99` | 35504 |
| `evidence/lane-c-round4-recheck/operator-rule-comment.json` | `7ddd3b34bc98faefac47cd36d1f7ea6973ae057599fcdb9bb57ba192aa87c796` | 4861 |
| `evidence/lane-c-round4-recheck/preregistration.md` | `cec38294de516c70dace2ddddc371e8a5df97eed9e0820a8e9c79f6957344e53` | 8563 |
| `evidence/lane-c-round4-recheck/CONSUMER_PINLIST.sha256` | `cb933ea60be5d98964a1d7b8cc51163a7da9dc56bb0a28cea1bfd7cd39f36f14` | 33391 |
