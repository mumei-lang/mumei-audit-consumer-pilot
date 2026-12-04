# iteration-2 v2 evidence independent consumer re-check

This lane adds a consumer-side reimplementation of the iteration-2 v2 evidence checks in `scripts/recheck_iteration2_v2_evidence.py`. It does not import or execute producer code. The committed bundle in `evidence/iteration2-v2-synthetic/` is explicitly synthetic and is machinery evidence only.

## Verified consumer-side properties

For a bundle whose artifact references are backed by bytes, the consumer independently verifies:

- strict JSON decoding with duplicate-key, float, malformed-input, and non-finite-number rejection
- exact `mumei-demo.iteration2-evaluation-plan/v2` and `mumei-demo.iteration2-measurement-report/v1` schema surfaces
- canonical plan digest recomputation using sorted-key compact UTF-8 JSON excluding top-level `plan_digest`
- report-to-plan digest binding, exact cohort coverage, row and distinct-defect denominator recomputation
- exact machine-applicable classification decision-table behavior, including the strict distinction between `refuted` and `not proven`
- per-row classification re-application from frozen primary baseline booleans only; outcome pairs are never rederived into booleans
- verbatim agreement between report-row baseline outcomes/booleans/`artifact_row_reference` and frozen plan `baseline_labels`/`baseline_labels_binding.row_mapping`
- exact-key allowlists plus recursive scans against merged or bare outcome laundering
- separation of direct requires-witness vacuity vocabulary (`nonempty_witness_replayed`, `witness_inconsistent`, `unknown`, `not_established`) from baseline defect witness retention vocabulary (`retained`, `excluded`, `unknown`, `not_established`)
- sha256 recomputation for candidate-manifest bytes, iteration-1 baseline artifact bytes, row evidence bytes, vacuity artifact bytes, and retention artifact bytes
- vacuity and retention artifact schema/boundary exactness and agreement between the artifact-internal verdict and the report-row claimed verdict
- existence and basic shape of iteration-1 artifact rows referenced by `row_mapping`; absent bytes or absent rows make the lane `not_established`

The fixture uses `correct_behavior_retained` for a baseline-correct row with post-replacement outcomes `(buggy refuted, fixed proven)`, while a training fixture row expresses the real-corpus false-acceptance outcome pair `(buggy proven, fixed proven)` as frozen inputs. Neither fixture row is real evidence.

## Producer-declared versus consumer-verified

The result object separates `consumer_verified` from `producer_declared_not_consumer_verified`. Candidate-generation provenance, declared visibility completeness, freeze-time process ordering, held-out non-access, solver outcomes, and semantic properties remain producer-declared unless separately established by independent machinery. Missing artifact bytes are never treated as verified.

## Schema amendment seam

Producer v2 schema amendment is pending for candidate provenance vocabulary and machine-readable cohort baseline composition/measurability. Amendment-sensitive assumptions are isolated in constants near the top of the consumer script: `PLAN_TOP_LEVEL_KEYS`, `COHORT_EXACT_KEYS`, `BASELINE_BINDING_KEYS`, `REPORT_TOP_LEVEL_KEYS`, `REPORT_ROW_KEYS`, `CANDIDATE_PROVENANCE_CLASSES`, and `WITNESS_PROVENANCE_CLASSES`. Core byte/digest/verdict/cross-row machinery is independent of that amendment and is expected to survive it.

## Boundary

The lane outcome vocabulary is only `verified` or `not_established`. `verified` means internal consistency, digest integrity, schema exactness, classification re-application, and artifact-byte verdict agreement. It is never correctness, adequacy, approval, resolution, separation, detection, or semantic-equivalence evidence. The synthetic fixture must carry explicit synthetic provenance/marks and must never be promoted to a real iteration-2 cohort or measurement result.

## Negative coverage

`tests/test_iteration2_v2_consumer_recheck.py` covers digest mismatch, missing artifact bytes, malformed artifact JSON, verdict mismatch in both witness artifact families, cross-vocabulary injection in both directions, baseline boolean and artifact-row-reference tampering, cohort coverage mismatch, wrong classification, operational-failure precedence, floats, duplicate keys, real-looking provenance, false synthetic markers, undeclared provenance retained laundering, merged/bare outcome injection, decision-table oracle violation, denominator/candidate byte-count/digest tampering, missing iteration-1 row references, wrong artifact schema, boundary tampering, and CLI non-zero failure.
