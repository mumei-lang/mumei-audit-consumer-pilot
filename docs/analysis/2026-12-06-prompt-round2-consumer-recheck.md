# Prompt round 2 consumer recheck

Date: 2026-12-06. Consumer-pilot independently rechecks merged mumei-demo#794 from vendored bytes. This is byte pinning, benchmark row aggregation, completion accounting and document-consistency validation only. It is not measurement truth, implementation correctness, semantic equivalence, causal adequacy, approval, productivity, or outcome-quality evidence.

## Result

`scripts/validate_prompt_round2_recheck.py` returns `verified` for `metrics/prompt-round2-recheck/v0.json`. All 10 raw artifact pins match exactly. False acceptance is recomputed as `buggy=proven` and `fixed=proven`; rows with `buggy=proven` but non-`proven` fixed outcome are not counted as false acceptance.

## Independently recomputed findings

- Arm A false acceptance: `[1, 3, 3, 2, 2]`, mean 2.2. Arm B: `[2, 2, 0, 1, 2]`, mean 1.4.
- Round-paired differences A−B: `[-1, 1, 3, 1, 0]`, mean 0.8. Bootstrap percentile interval with 10,000 resamples and Python random seed 0: `[-0.4, 2.0]`, which includes zero.
- both_right means: arm A 47.6, arm B 49.6; regression `47.6 - 49.6 = -2.0`, so the pre-registered guardrail holds.
- All 10 artifacts contain 71 cases; every case has usage attempts exactly 1. No vendored void round exists.
- Arm A prompt hash is constant `e372d5f9471d9762`; arm B is constant `2c7a4b1d1b47d493`; model is `openai/gpt-6-luna`; verifier is `mumei 0.7.3` at `fb5b4652fe9f80d6159bcbdb1fe71e654f8c31b3`, dirty false.
- Reading rule 3 is the consistent pre-registered classification: the interval includes zero and the guardrail holds. The report's no-fa-reduction-claim and exit-target-not-met statements are consistent with the byte-recomputed values.
- Provider probe HTTP 200 is producer-reported but not independently byte-established from the vendored artifacts.
- Secondary antecedent-vacuity survival is producer-reported but not independently byte-established because the vendored artifacts lack mutation-evaluation rows/per-operator outputs.

## Producer patch digest

`patch_digest_input = git diff --binary --full-index 0407a371190eae98480ab16edec9c5946827171b^1 0407a371190eae98480ab16edec9c5946827171b`

- merge commit: `0407a371190eae98480ab16edec9c5946827171b`
- patch sha256: `f682c45001340755cbf2c6c77ea5820979814ddb7117f0156a41a9a7cc934114`
- bytes: 1853231
- git blob sha: `149d40338ee6804105d2b739e3cff56689c75351`

## Digest pins

| artifact | sha256 | bytes |
|---|---|---:|
| `metrics/prompt-round2-recheck/v0.json` | `d4e438752b803d5ccab74ade621aaccc60f0c8a7201c5383a843cada575e5fd8` | 11536 |
| `scripts/validate_prompt_round2_recheck.py` | `9f576049f0b0529611eb8cdcdd009317f58d01b6182e9924c21f8cc1e98cea2b` | 10644 |
| `evidence/prompt-round2-recheck/demo-794.patch` | `f682c45001340755cbf2c6c77ea5820979814ddb7117f0156a41a9a7cc934114` | 1853231 |
| `evidence/prompt-round2-recheck/producer/docs/2026-12-06-prompt-round2-results.md` | `bb20ad0f0c033413b0e045ca070ecc368ead6a5755346bac3ec7cea40d72d72d` | 4627 |
| `evidence/prompt-round2-recheck/producer/docs/2026-12-06-prompt-round2-preregistration.md` | `5fbcd03278d9fcf37922273fab634fc09138a80eca9af1f9961991ef75e44f48` | 3779 |
| `evidence/prompt-round2-recheck/CONSUMER_PINLIST.sha256` | `16d921e04f5cd7959adb6bbb56c7ec2ebc46de2125fe05d496cd270e7be4a8c2` | 1416 |
