# Round-5 consumer readiness

Date: 2026-12-05
Status: post-round-4 consumer readiness inspection

## Boundary

This document records consumer validation readiness only. It does not pre-accept round-5, and does not claim correctness, adequacy, approval, live defect detection, resolution, separation, or semantic equivalence.

## Current registry and validator state

- `scripts/iteration2_producer_compatibility.py` contains an explicit round-4 producer revision entry for commit `ead82d628f34bd5bc9b08d4d4abf56adcedaf046`; round-5 will require a new explicit reviewed entry and must not inherit acceptance silently.
- `REPLAY_WITNESS_SCHEMA_V1` is already recognized in `scripts/recheck_iteration2_v2_evidence.py`, so round-4's v1 witness packaging does not require a schema hardcode update by itself.
- Stage-2 replay handles v1 sidecar raw control witness closure and stage-3 now has the pre-refusal compatibility profile. Round-1/2/3/4 compatibility differences are therefore explicit rather than silently rewritten.
- The evidence-menu rehearsal for round-4 validates all evidence classes, while exact transcript replay remains honestly `not_established` for two rows.

## Round-5 readiness checklist

Before accepting a round-5 bundle, the consumer lane must check:

1. new producer commit has an explicit compatibility registry entry;
2. plan digest, policy digest, refusal accounting, and candidate coverage are strict and exact;
3. sidecar manifest schema/version and executor/libz3 digests are pinned;
4. vacuity witness schema remains within recognized v0/v1 compatibility or receives a new normalization profile;
5. stage-0/1/2/3 validators are run before any narrative interpretation;
6. exact replay and negative-control evidence are kept distinct: transcript mismatch, missing bytes, environment failure, and measurement classification are different terminal states;
7. any new corpus rows receive row-level watch notes rather than being folded into aggregate trend claims.

## Gaps carried into round-5

- Real altered-Z3 negative-control data is still not established unless task 16 lands separately.
- Round-4 exact transcript replay has recorded mismatches for PY08-D01/run2 and RS01-D04/run2; round-5 readiness must not treat those as resolved.
- B5 reviewer-time machinery exists, but T7 third execution is separately required before adoption-journey C2/C6 measurability is established.

## Readiness conclusion

Consumer validators are structurally ready for a round-5 bundle that preserves round-4 v1 sidecar/witness shapes, subject to explicit producer-revision registration. They are not ready to accept a changed witness schema, changed sidecar schema, or altered refusal accounting without a new compatibility profile.
