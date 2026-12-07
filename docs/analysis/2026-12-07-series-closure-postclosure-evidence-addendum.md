# Series closure post-closure evidence addendum

Date: 2026-12-07
Status: additive integration snapshot; the 2026-12-06 closure document and all historical evidence bytes are not rewritten

## Boundary

This addendum integrates measurement evidence that was produced and independently consumer-rechecked after `docs/analysis/2026-12-06-series-closure-final-integration.md` was merged. It is an evidence-inventory closure update only: byte/manifest/row/scoreboard recomputation, never correctness, measurement truth, adequacy, statistical significance, approval, release readiness, semantic equivalence, productivity, defect absence, lane reliability, or outcome-quality evidence.

The original closure document remains historically valid for the evidence then available. This addendum does not supersede its unresolved-gap inventory; it extends the corpus with the later consumer-rechecked measurement lanes below.

## Integrated post-closure measurement lanes

| consumer PR | lane | independent byte result | recomputed measurement facts |
|---|---|---|---|
| [#360](https://github.com/mumei-lang/mumei-audit-consumer-pilot/pull/360) | generic-class-base remeasurement | 50/50 internal artifact entries exact | click rows 176→159, distinct fingerprints 173→158, 15 fully removed fingerprints, 0 added fingerprints, 0 verification-status transitions; packaging/requests/urllib3/dateutil unchanged; extraction `full` in all five repositories |
| [#361](https://github.com/mumei-lang/mumei-audit-consumer-pilot/pull/361) | precondition/tx.origin remeasurement | 50/50 internal artifact entries exact | all five repositories unchanged: removed/added fingerprints 0, verification-status transitions 0, extraction `full`, spec-extraction-gap delta 0, before/after `audit.json` byte-identical |
| [#362](https://github.com/mumei-lang/mumei-audit-consumer-pilot/pull/362) | detector-batch remeasurement | 54/54 internal artifact entries exact | packaging 190→191 rows and 183→184 distinct fingerprints; urllib3 167→168 rows and 165→166 distinct fingerprints; each addition is one informational coverage-row fingerprint containing `html_text_injection_sink`; requests/click/dateutil unchanged; removed fingerprints and verification-status transitions 0 in all five repositories |
| [#364](https://github.com/mumei-lang/mumei-audit-consumer-pilot/pull/364) | error-swallow remeasurement | 54/54 internal artifact entries exact | all five repositories unchanged: added/removed fingerprints 0, verification-status transitions 0, before/after `audit.json` byte-identical |
| [#365](https://github.com/mumei-lang/mumei-audit-consumer-pilot/pull/365) | Solidity division remeasurement | 50/50 internal artifact entries exact | all five repositories unchanged: added/removed fingerprints 0, verification-status transitions 0, before/after `audit.json` byte-identical |
| [#366](https://github.com/mumei-lang/mumei-audit-consumer-pilot/pull/366) | resource-lifecycle remeasurement | 50/50 internal artifact entries exact | all five repositories unchanged: added/removed fingerprints 0, verification-status transitions 0, before/after `audit.json` byte-identical |
| [#368](https://github.com/mumei-lang/mumei-audit-consumer-pilot/pull/368) | Go loop-deferred-close remeasurement | 50/50 internal artifact entries exact | all five repositories unchanged: added/removed fingerprints 0, verification-status transitions 0, before/after `audit.json` byte-identical |
| [#369](https://github.com/mumei-lang/mumei-audit-consumer-pilot/pull/369) | post-#1711 specimen measurement | 115/115 internal artifact entries exact | 16 original specimens present; defect-status counts recomputed from each `audit/coverage.json` total 50/171 detected; `go-02-logscan-cli` 4/10 with 0 fixed false alarms; `sol-01-token-vault` 1 fixed false alarm; every specimen audit exit 0 and fixed-finding count accounting consistent; `run.log` agrees with recomputed table |

## Closure-status update

With these lanes integrated, all measurement series currently assigned to this consumer lane remain closed as evidence-inventory lanes. Closure means the available producer evidence has been inventoried and independently byte/row/scoreboard-rechecked where possible. It does not mean the underlying measurements are correct, adequate, significant, complete, semantically valid, productive, or release-approved.

The following boundaries from the original closure remain unchanged:

- exact-executor replay environment remains open;
- `llm_request_id` was never captured and is unrecoverable;
- producer-reported provider preflights and other items listed in the original closure remain producer-reported or not independently byte-established where their raw behavioral evidence is absent;
- mutation operator implementation correctness remains not established;
- consumer rechecks do not execute or trust producer mutation machinery.

Weekly lane capture, manual-deviation capture, and T7 sixth execution are process-evidence lanes rather than measurement-series rows, so they are outside this closure addendum.

## Digest pins

| artifact | sha256 | bytes |
|---|---|---:|
| `docs/analysis/2026-12-06-series-closure-final-integration.md` | `58a0e77264bb3309eef1ed36d5d6fd65c5d375562f2afe50e457de682ae60c08` | 5585 |
| `evidence/generic-class-base-recheck/generic-class-base-remeasurement.tar.gz` | `d66f2446a2843e4b37cab2618e5cf5881a3a3cc766d98f13ac3359962ba38eae` | 705539 |
| `metrics/generic-class-base-recheck/v0.json` | `fc542731626dfc1b13419418ae236f07493cf3f90cf5584c1c14ca436a2d710a` | 4837 |
| `docs/analysis/2026-12-07-generic-class-base-consumer-recheck.md` | `cc25945cf5d1f5b42712f5be3018b250e8de673cfcd5dade62ae8099bfa26c36` | 2477 |
| `evidence/precondition-txorigin-recheck/precondition-txorigin-remeasurement.tar.gz` | `7d296675b3e57e6701c4c919a5907c9c77a2c3cd8080323cc3212fa6f29395c4` | 703165 |
| `metrics/precondition-txorigin-recheck/v0.json` | `97cc36bfc7917e222e6765b1e17dcf5104e49744aff3b5613f804cc901992d4e` | 2941 |
| `docs/analysis/2026-12-07-precondition-txorigin-consumer-recheck.md` | `02c3038a4bb1e0d41e66e504a5acd088b938852c1a776022ce14e89302142b38` | 1991 |
| `evidence/detector-batch-recheck/detector-batch-remeasurement.tar.gz` | `10026e6b1bb68d6becb08e29a6b9fca7d2df17326f880a7df67462dfd2f52a62` | 704620 |
| `metrics/detector-batch-recheck/v0.json` | `0f6d16189d520c45e43dc9401c63885235b97c6d99818693fc4c1619ca796b42` | 4393 |
| `docs/analysis/2026-12-07-detector-batch-consumer-recheck.md` | `3f7e939c5f19f6d0877ac0a422ca3fe3676a5eed523862449db6f0252a0837a3` | 2255 |
| `evidence/error-swallow-recheck/error-swallow-remeasurement.tar.gz` | `e923c47857c43e799bf709d07ee30a73291d773b38c49d1a46452073890dba06` | 705382 |
| `metrics/error-swallow-recheck/v0.json` | `19dc86ab5b47a5535324eafb7be35c036d78837ecdd9cd7c80e57d811d32b99e` | 3718 |
| `docs/analysis/2026-12-07-error-swallow-consumer-recheck.md` | `6f066f98523e491870da42af16aa912c9bb06a15f756418f00449b61a414fde4` | 1501 |
| `evidence/solidity-division-recheck/solidity-division-remeasurement.tar.gz` | `b80740eba9b42225b6dbf5c3092bf5d0019b6ba8f370991832eec516e42ffa33` | 693949 |
| `metrics/solidity-division-recheck/v0.json` | `e017018a70cd4ac63babdf639623287f242e9d847a0f706f113e6165876af860` | 3722 |
| `docs/analysis/2026-12-07-solidity-division-consumer-recheck.md` | `ca0969cd67d67fd277bbe70c44a35ad63cd070603f4577bf33718c7a0a6b1a56` | 1591 |
| `evidence/resource-lifecycle-recheck/resource-lifecycle-remeasurement.tar.gz` | `a423d804dc9f6071c899c94b68a834602dab85a7d27e51a3574183fedfbc96a0` | 693881 |
| `metrics/resource-lifecycle-recheck/v0.json` | `0d683663b6e45408756244e9802ebf72e8d9c897bce078a37ab901f81ef5ba96` | 3058 |
| `docs/analysis/2026-12-07-resource-lifecycle-consumer-recheck.md` | `92737e7261087fa2f4ff296f29ab76c0c8825fd9bfc418937a882caacef28f60` | 1599 |
| `evidence/go-loop-deferred-close-recheck/go-loop-deferred-close-remeasurement.tar.gz` | `e6da515eca33a4f29c21b0b84bd65977add85d41c9eba62faee7a14080b4f4ef` | 966168 |
| `metrics/go-loop-deferred-close-recheck/v0.json` | `b1dba5b2697375d1f10706d1cb853f309db8cd03f10e66fc72a4423b42e0d852` | 3063 |
| `docs/analysis/2026-12-07-go-loop-deferred-close-consumer-recheck.md` | `aefe0253c00a46fae781eefb0681f302d44bfa135c57dd8c4df85010d84b79a6` | 1633 |
| `evidence/specimen-1713-recheck/post-1711-specimen-measurement.tar.gz` | `58f643e49339c42fe490df6bcdbf360295cbe94713074adfdd008c5024dd8dae` | 283765 |
| `metrics/specimen-1713-recheck/v0.json` | `6965547d424dd8f1121859f7df36e1d28ff0e9f77521118cc96c8eacf22946f6` | 4553 |
| `docs/analysis/2026-12-07-specimen1713-consumer-recheck.md` | `76330cc0fbf54b7d93d260b7f81d2eacd2f3520330b9acc5771cebed3b5aed91` | 1840 |
