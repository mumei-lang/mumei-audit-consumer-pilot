# T7 sixth real-consumer execution — payment ledger re-execution

Date: 2026-12-07
Status: sixth scored execution; longitudinal process replicate only

## Boundary

This document records path coherence and process evidence only. It does not claim correctness, adequacy, approval, live defect detection, defect absence, resolution, separation, host semantic equivalence, speed, reviewer productivity, lane reliability, adoption success, or outcome quality. Round-5/6/7 outcome artifacts were not used as execution inputs.

## Pre-registration and timing gate

The sixth execution pre-registration remained unchanged at digest `18953de8c74a27c62864fb559512c7ab7e49a02e7d461e3fdeeb45a644a714bf`; its finalization commit is `1063a02ca2c709f1d2f40fe317900a3c1d94d426`.

The weekly-observation timing gate was satisfied before execution: the first pre-registered weekly `schedule` observation was captured in [#371](https://github.com/mumei-lang/mumei-audit-consumer-pilot/pull/371), final structural validation returned `verified`, and that evidence PR merged as `08a42483e9f1425668f112ef559f6e0c035b55b2`.

`execution_started_at` is `2026-12-07T17:19:54Z`, recorded in `raw/execution-start-record.json` before consumer-journey evidence was read. The measurement-generation label is `t7-fifth-machinery-generation`; pinned T7 machinery digests matched the pre-registration at execution start.

## Noise-gate integration and scores

Each criterion received a separate `scripts/validate_adoption_noise_gate.py` input. Machine inputs/results are preserved in `raw/noise-gate-inputs.json` and `raw/noise-gate-results.json`.

| criterion | noise gate | execution score | basis |
|---|---|---|---|
| C1 gate consumption precedes review effort | established | established | fresh audit artifact run `47877555494` was read at `2026-12-07T17:22:59Z`, before candidate-disposition review at `2026-12-07T17:26:01Z` |
| C2 machine-verified/human-judgment partition respected | not-measurable | not-measurable | automation-assisted execution has no independent human reviewer partition |
| C3 every candidate reaches explicit disposition | established | established | candidate-list validation outcome `verified`, candidate_count 1, disposition_count 1 |
| C4 adopted `.mm` freshly verified in consumer tree | established | established | fresh verification exit 0/status success using digest-pinned executor/input/runtime records |
| C5 post-adoption verification operates on T4 cadence | established | established | periodic run `47879952117` was created after execution start, completed successfully, and freshness validation outcome was `verified` |
| C6 friction and reviewer time first-class | established | established | reviewer-time validation outcome `verified`; friction explicitly captured, including backfill disclosure |
| C7 suppression/reversal governance-recorded | established | established | suppression governance validation outcome `verified`, active suppressions 2, governed suppressions 2 |

Noise-gate `established` is only permission to score; it is not itself criterion establishment. C2 remains structurally `not-measurable`; this is a measurement-design boundary, not a defect.

## Freshness path

The initial workflow-dispatch attempt failed with a permission error. The execution used the pre-registered transparent nonce fallback through reviewed PR [#373](https://github.com/mumei-lang/mumei-audit-consumer-pilot/pull/373). The fallback merge commit was `bf47134f8a981c5f390fe1f61fc92447a9f03b2a`; its patch digest input was `git diff --binary --full-index bf47134f8a981c5f390fe1f61fc92447a9f03b2a^1 bf47134f8a981c5f390fe1f61fc92447a9f03b2a`, patch sha256 `a8238489f4184ef80e25661c37d1ba917e0ea65a0755b0af5e41d866570ce335`, bytes 753, git blob sha `15a8d3ab993e99a3d9a10c2d0bb8a20e2cd3f336`.

The merge triggered periodic run `47879952117` at `2026-12-07T17:32:15Z`, after `execution_started_at` `2026-12-07T17:19:54Z`; the run completed successfully at `2026-12-07T17:32:31Z`. `scripts/validate_periodic_freshness.py` returned `verified` with `freshness` `execution-start-or-later`.

The nonce is process-trigger evidence only. It is not measurement evidence and does not itself establish lane reliability or correctness.

## Execution-specific evidence and limitations

- Actor model: automation-assisted agent execution, explicitly not independent human review.
- Existing adoption state was not reset to manufacture freshness; it is recorded as friction (`preexisting_adoption_state`).
- Workflow-dispatch permission failure and fallback latency are recorded as friction (`workflow_dispatch_permission_failure`).
- Historical suppression rationale remains unavailable and is recorded as friction; no original rationale is reconstructed or invented.
- Several reviewer-time events were appended after the underlying step completed; this is recorded as `reviewer_time_logging_backfilled`. Elapsed times are capture times, so duration precision is limited.
- Initial in-progress record envelope fields were aligned to fifth-generation schema shapes before scoring; this correction batch is recorded as `schema_envelope_correction` friction. Final raw bytes use the aligned envelopes.
- The fresh migration execution had one candidate, `payment_ledger.split_cents`, with execution state `blocked`; the explicit disposition was `adopt-with-edits` for process continuity with the active adoption fixture. This is not a correctness, approval, semantic-equivalence, or outcome-quality claim.
- Artifact digests and byte counts are indexed in `evidence/t7-sixth-execution/artifact-digest-index.json` (63 raw files).
- `true` population/environment fields in noise-gate inputs encode the pre-registered match-or-not-applicable rule for this payment-ledger process journey; they do not assert iteration-2 cohort measurement properties.

## Longitudinal process measurements

Comparison is limited to the pre-registered process measurements, with exact incidence counts and no threshold or adoption-quality inference.

| measurement | fifth execution | sixth execution |
|---|---:|---:|
| freshness trigger fallback incidence | 1/1 | 1/1 |
| fresh periodic artifact available before scoring | 1/1 | 1/1 |
| ordering deviation count | 1 | 0 |
| reviewer-time backfill incidence | 1 | 1 |
| schema/vocabulary drift correction count | 0 | 1 |
| missing provenance/friction count | 0 | 0 |

## Raw artifact digest pins

The complete recursive raw-artifact index is `evidence/t7-sixth-execution/artifact-digest-index.json`, sha256 `da42015ba1a1b8a23e0807450ab308ff8ef7bc39f0156939d620bbf537a0764c`, bytes 9751. Key artifact pins:

| artifact | sha256 | bytes |
|---|---:|---:|
| `raw/execution-start-record.json` | `a0d50b3db28b7b5f3ba8ceed625b14e47c35ad734b0f838c4b49860f2cd3b882` | 481 |
| `raw/gate-reading-record.json` | `acba351b19d5ffeaebf322b2fe69f85bdf5225c95d764e82894c515027a00c7e` | 554 |
| `raw/audit-artifact-download/mumei-audit-evidence.zip` | `09883f267154a69129de13e7b437ace4e1fcf8707b183b602648fd97435eaf09` | 14353 |
| `raw/audit-artifact/audit.json` | `8f4ce1ada52f2273c0102624425a8c7f2441765e7574f8f79e2629304deaf261` | 17433 |
| `raw/audit-artifact/migration-execution/migration_execution.json` | `092bd7533e79119d4223a962c0f40fdd67bad82790088390ac4b91cf743c4e29` | 6264 |
| `raw/migration-candidate-list.json` | `5c6ab35e5b2998c15d6b4d148162007c7ec003b570b5e3f153c85e8656e8981e` | 840 |
| `raw/review-record.json` | `27b388724d9d62c60e156886de496c66a82d0c97f74d97259cd2c0fc0086464d` | 872 |
| `raw/candidate-list-validation.stdout.json` | `ed31d81aaf647f7e7ce28fd94af0d4aafef8a315b0adaf1c7651f2cbe6649823` | 355 |
| `raw/adoption-manifest.json` | `9307291accbb7cf54e5f1aa36306e816d5e332e352d1867f783a311ade62dd7c` | 1430 |
| `raw/verification-run-record.json` | `620da9154d942bf4daef184dd70492ee1a01100b6d3f839871f3c280a9fb1e46` | 891 |
| `raw/verify.stdout.json` | `efaaa5c8eb73a91c66b718fe267807a51d9f5bacaadb1ab4e9ba4a8b35a6ae6e` | 1265 |
| `raw/verify.stderr.log` | `62271b0d0ac97c4549d0f8f5cba65ca7657520d0eee2503ed2c60c772a4c18a3` | 1026 |
| `raw/local-execution-log.jsonl` | `0af111765db7a303307ea213d5a1554ceca8c553a65e4ca10b04a7d290d18d33` | 409 |
| `raw/local-verification-cache/verification_cache.json` | `a0dfa5d043d363589829f2746f3a0141e5166153ee883811a8fba56ad47f121b` | 301 |
| `raw/local-verification-cache/mumei_cache_marker` | `d639d8e7433b4f1121a55353ae260cc47397641a5fb6ef3bc1ebe0fb3972fc61` | 19 |
| `raw/periodic-trigger-initial.json` | `18a92a35f93acaafc871fdc51cc9386ba9534b2cef417eec843bd9f05fb4b91b` | 275 |
| `raw/periodic-trigger-fallback-nonce.json` | `881e0b84eb3418366e2ad68b324d3338f6ac9db05b1b4f3aade7ed777838c1e2` | 523 |
| `raw/periodic-trigger-outcome.json` | `f5ef71c15c561b31a345fbeae7240f590b7434377190010103b7dd54933305d2` | 553 |
| `raw/periodic-lane/run-metadata.json` | `6660975df5ddf3660e15facb31f00a2b2c92abbbda60d34299af06515ab488df` | 439 |
| `raw/periodic-lane/artifact-download/mumei-post-adoption-periodic-verification.zip` | `078e12d183a0fc1a53b64594d5a299349f6bd22ae8a7836166ea6bcff1003db7` | 1553 |
| `raw/periodic-lane/artifact/index.json` | `0177382c1f5921533fcde77354fac5e675af0264db4a4c27c5be7df3013af41e` | 328 |
| `raw/periodic-lane/freshness-validation.json` | `7e49aeaf780239922f33a50dd9fd9cebe05559a4e000b3851fb6d3f8028565f7` | 352 |
| `raw/periodic-lane/freshness-capture-record.json` | `117c9d7b20b93d928e800cfde8b379c7b2a6dd3eeedd7df9f26a26abf7979c9c` | 1732 |
| `raw/suppression-governance.json` | `2c67d8fb4fbca24641d8e153350bd45325f1dea51b456e7849fc3e6b04070a33` | 1688 |
| `raw/suppression-governance-validation.stdout.json` | `bf7939c729ccf9a1a15b5e2cf0459a484e8449198040fd63d1607841ceab634b` | 367 |
| `raw/reviewer-time-events.jsonl` | `ee7adf39680b434dc39047e46c804093e2246022781117933355dbb0694f342f` | 7638 |
| `raw/reviewer-time-closeout.json` | `ec8f83155005eb9342c48d560f47f3599a069f776e7321b4de82800dd8b54a08` | 596 |
| `raw/reviewer-time-validation.stdout.json` | `99255c570f61c1b69d35fcd712081ad1029ae986e577110fea3fafea2804ae92` | 952 |
| `raw/friction-log.json` | `0b24f3c1dcfea67f3732fcb209c163b56467601482e2d8e2e97a46df3d863ee0` | 1403 |
| `raw/noise-gate-inputs.json` | `76f89db6570da5bfeffb0eb8a95c77455e7677052efc4934c3d2bc907df2c7ab` | 4490 |
| `raw/noise-gate-results.json` | `e64a92184402262f64cb8d02fdfeebc2695e7068d8a1c80bc700206fbcfba20b` | 2509 |
| `raw/capture-log.json` | `24633faffa82528588016593ebcaa229850066968013af9a7ada0077b79053bc` | 567 |

## Non-criteria not used

Zero findings, all-candidate adoption, semantic equivalence, defect absence, speed, productivity, correctness, adequacy, approval, resolution, separation, lane reliability, adoption success, and outcome quality were not used as success criteria.
