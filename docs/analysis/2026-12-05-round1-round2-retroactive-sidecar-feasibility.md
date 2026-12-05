# Round-1/2 retroactive replay-sidecar reconstruction feasibility

Date: 2026-12-05
Status: feasibility analysis and verification-design proposal only — no reconstruction executed

## Boundary

This is evidence-completeness and measurement-integrity analysis only. It does not claim implementation correctness, adequacy, approval, live defect detection, resolution, separation, semantic equivalence, or that any reconstructed artifact reproduces the original measurement environment.

## Question

Can round-1/round-2 complete replay sidecars be reconstructed retroactively from vendored bundle bytes and existing machinery, and would such reconstruction be measurement-integrity legitimate?

## Available round-1/2 evidence

Both rounds contain:

- port digest pins in `artifacts/baseline_iteration1.json`
- benchmark input bytes in `inputs/benchmark.json`
- measurement plans, reports, generation artifacts, and manifest/report composition artifacts

Neither round contains a complete replay sidecar. In particular, the historical bundles do not contain the full runtime byte closure needed for independent executor replay.

## Port bytes: technically recoverable, with narrow provenance rules

The round-4 v1 sidecar manifest has overlapping port entries for every round-1/2 pinned port row:

| round | pinned port rows | overlapping round-4 sidecar keys | same buggy digest | same fixed digest |
|---|---:|---:|---:|---:|
| round-1 | 26 | 26 | 26 | 26 |
| round-2 | 29 | 29 | 29 | 29 |

Therefore the port `.mm` bytes can be recovered byte-for-byte from the round-4 sidecar for these rows, provided every imported file is re-hashed and equality with the round-1/2 pin is enforced fail-closed. This is not trust in round-4: digest equality over bundle-supplied bytes is the verification mechanism.

However, this only closes port-byte availability. It does not prove those bytes were present in the original round-1/2 measurement environment beyond the historical digest pins already recorded.

## Executor bytes: not legitimately reconstructable from current evidence

Round-1 pins executor sha256 `53be2798fc491b291e51edeabeb9cc87382be0e88bb87ca5c4445a2fa9d61394` at source commit `addc323d7ab5f6eecbd1754588945db96d2240c2`. The round-4 executor is sha256 `b2bc9b01808087994dac7b1642237d6a32d21aa291e4bfaabb4ce01c9f5bfe7f`; it is byte-distinct and cannot satisfy the round-1 pin.

Round-2 has `pins.mumei_binary: null`, so there is no historical executor byte identity to reconstruct against. Supplying any executor now would be a new compatibility input, never recovery of a pinned original input.

Rebuilding from source is not sufficient unless the exact output bytes match the historical sha256 pin. For round-1 that is theoretically checkable but not established. For round-2 even a successful build cannot be validated against a missing historical pin.

## z3 runtime: absent and unpinned

Round-1/2 do not carry pinned z3 runtime byte closure. Round-4's z3 runtime cannot be retroactively treated as the round-1/2 runtime because there is no historical z3 digest pin to compare against. The round-4 loader/soname evidence also shows why assuming environmental equivalence is unsafe.

## Vacuity witness raw values: not reconstructable as original inputs

Round-1/2 artifacts record vacuity-control outcomes/pass status but do not contain the raw witness values needed by the round-4-shaped stage-2 consumer validator. Round-4 witness artifacts cannot simply be reused because candidate contracts and measurement rows may differ across rounds; doing so would confuse a later round's measurement input with round-1/2 evidence.

## Integrity conclusion

A **complete measurement-legitimate original replay sidecar cannot be retroactively reconstructed** for round-1 or round-2 from presently persisted evidence. The blocker is not merely missing convenience packaging; executor and z3 runtime identity/closure plus vacuity witness raw values are absent or insufficiently pinned.

A **partial retroactive compatibility sidecar** is feasible for port bytes only. It can support diagnostic or compatibility experiments, but its results must be labeled `compatibility_reconstructed`, never original-exact replay and never verification of the historical measurement environment.

## Proposed verification design if reconstruction is later authorized

1. **Input inventory fail-closed**: enumerate round-1/2 required byte classes: ports, executor, z3 runtime, invocation contract, vacuity witness raw values.
2. **Port-byte import validation**: for every row, import candidate port bytes only if sha256 and byte count match the historical pin exactly; otherwise exclude the row and record `missing_evidence`.
3. **Executor provenance gate**: accept executor bytes only when they match a historical executor sha256 pin. If no pin exists (round-2), mark runtime closure `not_established` rather than selecting a convenient binary.
4. **z3 runtime gate**: require digest-pinned runtime bytes and a loader contract. If absent, do not execute as “historical replay”; any diagnostic run must use an explicitly declared altered/compatibility environment.
5. **Witness closure gate**: require raw vacuity witness values or a versioned compatibility profile that states exactly which stage-2 checks are impossible. Do not infer raw values from pass/fail outcomes.
6. **Manifest labeling**: reconstructed manifests must carry `reconstruction_class: compatibility_reconstructed`, source artifact digests, and a statement that they are not original sidecars.
7. **Consumer validation**: stage-2 may run only in a compatibility mode whose output vocabulary separates `verified_compatibility_replay` from original `verified`. Missing runtime/witness inputs remain `not_established`.
8. **No evidence rewrite**: historical round-1/2 records remain unchanged; any reconstruction is additive superseding evidence, never a repair of the original bundle.

## Recommendation

Do not execute retroactive reconstruction yet. First decide whether the desired product is (a) a narrowly useful compatibility diagnostic or (b) original measurement replay. Only (a) is currently feasible in part; (b) is not established by available evidence.
