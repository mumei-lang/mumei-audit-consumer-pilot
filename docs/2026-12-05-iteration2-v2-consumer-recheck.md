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
- candidate-manifest chain recomputation: raw manifest sha256/byte length, exact `mumei-demo.iteration2-candidate-manifest/v0` schema, exact entry keys, duplicate/missing/extra cohort-key rejection, exact union coverage of all plan cohort keys, per-entry candidate artifact byte presence, sha256, and byte count
- exact report-row `candidate_artifact` agreement with the manifest entry for that row cohort key
- policy-document chain verification for `producer_declared` candidates: pinned reference bytes must exist and recompute to the declared sha256; synthetic dry runs must carry null policy documents
- measurement executor coherence: synthetic candidates require exact singleton `synthetic_no_measurement`, while `producer_declared` candidates require `pinned_binary` with exact 40-hex `source_commit`, sha256 binary pin, and version
- sha256 recomputation for candidate-manifest bytes, iteration-1 baseline artifact bytes, row evidence bytes, vacuity artifact bytes, and retention artifact bytes
- vacuity and retention artifact schema/boundary exactness and agreement between the artifact-internal verdict and the report-row claimed verdict
- exact iteration-1 baseline artifact schema `mumei-demo.replacement-implementation-recheck/v0`; canonical `rows[id=<id>,run=<run>]` row-reference resolution; row key position agreement; duplicate-row rejection; and verbatim flat-field agreement for `baseline_buggy_outcome_verbatim`, `baseline_fixed_outcome_verbatim`, `baseline_is_false_acceptance`, and `baseline_is_correct_behavior`
- retention artifact `defect_id` agreement with the report row cohort defect id
- machine-readable `baseline_composition` recomputation and structural measurability: a cohort with zero false-acceptance distinct defects cannot establish false-acceptance classifications, and a cohort with zero correct-behavior distinct defects cannot establish correct-behavior classifications

The fixture uses `correct_behavior_retained` for a baseline-correct row with post-replacement outcomes `(buggy refuted, fixed proven)`, while a training fixture row expresses the real-corpus false-acceptance outcome pair `(buggy proven, fixed proven)` as frozen inputs. Neither fixture row is real evidence.

## Producer-declared versus consumer-verified

The result object separates `consumer_verified` from `producer_declared_not_consumer_verified`; when the outcome is `not_established`, `consumer_verified` is empty and `consumer_verification_scope` describes only the checks attempted. Candidate-generation provenance, policy-document authority/authenticity, pinned executor binary existence/authenticity, declared visibility completeness, freeze-time process ordering, held-out non-access, solver outcomes, and semantic properties remain producer-declared unless separately established by independent machinery. Missing artifact bytes are never treated as verified. The producer schema permits a vacuity `unknown`/`not_established` row without an artifact digest; this consumer deliberately strictens that position to byte-backed verification only and reports it as schema-valid but bytes-absent, therefore not verified. Vacuity artifact candidate-level relevance beyond schema/digest/plan binding and candidate-level relevance of row evidence are listed as producer-declared because the current schema does not encode enough edges for independent verification.

## Real-shaped bundles and synthetic non-promotion

The machinery accepts real-shaped bundles structurally: `producer_declared` candidate provenance with exact `trust_basis=producer_declaration_only_not_machine_verified`, non-`synthetic://` artifact references, and `report.synthetic=false` are not automatic failures. Those producer declarations remain unverified. The schema reference revision is mumei-demo merge commit `5e6fbc6f750e58aae8ef316e74a5028113ba0904` (#593).

The committed bundle remains explicitly synthetic. When `bundle.synthetic_fixture=true`, the consumer additionally requires synthetic candidate provenance, `synthetic://` references, `report.synthetic=true`, and explicit synthetic markers in JSON artifacts where the artifact schema permits such a marker. The schema-exact candidate manifest cannot carry an extra top-level `synthetic` key, so its evidence class is enforced through pin/report/provenance/executor coherence rather than an impossible schema violation. This non-promotion rule applies only to synthetic bundles; it is not a structural rejection of real-shaped evidence.

Amendment-sensitive assumptions remain isolated in constants near the top of the consumer script: `PLAN_TOP_LEVEL_KEYS`, `COHORT_EXACT_KEYS`, `BASELINE_BINDING_KEYS`, `REPORT_TOP_LEVEL_KEYS`, `REPORT_ROW_KEYS`, `CANDIDATE_PROVENANCE_CLASSES`, and `WITNESS_PROVENANCE_CLASSES`.

## Boundary

The lane outcome vocabulary is only `verified` or `not_established`. `verified` means internal consistency, digest integrity, schema exactness, classification re-application, and artifact-byte verdict agreement. It is never correctness, adequacy, approval, resolution, separation, detection, or semantic-equivalence evidence. The synthetic fixture must carry explicit synthetic provenance/marks and must never be promoted to a real iteration-2 cohort or measurement result.

## Negative coverage

`tests/test_iteration2_v2_consumer_recheck.py` covers digest mismatch, missing artifact bytes, malformed artifact JSON, verdict mismatch in both witness artifact families, cross-vocabulary injection in both directions, baseline boolean and artifact-row-reference tampering, cohort coverage mismatch, wrong classification, operational-failure precedence, floats, duplicate keys, real-looking provenance, false synthetic markers, undeclared provenance retained laundering, merged/bare outcome injection, decision-table oracle violation, denominator/candidate byte-count/digest tampering, missing iteration-1 row references, wrong artifact schema, boundary tampering, CLI non-zero failure, real-shaped positive acceptance, real iteration-1 flat-row compatibility, invented nested baseline-row rejection, artifact-schema skip prevention, retention defect mismatch, wrong-key row mapping, duplicate iteration-1 rows, bytes-absent vacuity control failure, and structural unmeasurability.

## Bundle declared-class consistency

The bundle evidence class has exactly one consumer-recognized declaration surface. A synthetic bundle must be synthetic in the pin, report, candidate provenance, references, and explicit JSON artifact markers. A real-shaped bundle must have `synthetic_fixture=false`, `report.synthetic=false`, declaration-only `producer_declared` candidate provenance, non-`synthetic://` references, and no top-level `synthetic` key in JSON artifacts. The consumer deliberately prohibits even `synthetic:false` inside real-shaped JSON artifacts rather than accepting a second evidence-class declaration surface; this is a consumer strictness choice, not a claim about producer semantics. Mixed real-shaped declarations with synthetic internals are fail-closed contradictions, not verified producer claims.

`plan_digest` inside vacuity artifacts remains schema-optional for the synthetic compatibility lane, where the consumer validates it when present. In a real-shaped bundle the consumer strictens the protocol: the vacuity artifact must carry `plan_digest` and it must equal the recomputed frozen plan digest. Absent or mismatched digests are not verified. This is consumer fail-closed strictness only; it does not execute the measurement executor or establish semantic correctness.
