# Round-1/2 partial diagnostic reconstruction execution

Date: 2026-12-05
Status: executed partial diagnostic only — original exact replay remains not established

## Boundary

This is `compatibility_reconstructed` partial diagnostic evidence only. It is never original exact replay, correctness, adequacy, approval, live defect detection, resolution, separation, or semantic-equivalence evidence.

## Execution

`scripts/reconstruct_iteration2_partial_diagnostic.py` was executed for round-1 and round-2 using the #193 design constraints:

- port bytes were accepted only when sha256 exactly matched historical pins;
- no executor bytes were supplied;
- no z3 runtime bytes were supplied;
- no vacuity witness raw values were supplied or inferred;
- no verifier execution was performed;
- outputs are additive evidence and do not rewrite the historical bundles.

Persisted outputs:

- `evidence/iteration2-real-bundles/round1/consumer_verification/compatibility-reconstructed-sidecar/partial-diagnostic-manifest.json`
- `evidence/iteration2-real-bundles/round2/consumer_verification/compatibility-reconstructed-sidecar/partial-diagnostic-manifest.json`

## Results

| round | port rows digest-verified | total pinned port rows | unique files | outcome |
|---|---:|---:|---:|---|
| round-1 | 26 | 26 | 20 | `compatibility_reconstructed` |
| round-2 | 29 | 29 | 22 | `compatibility_reconstructed` |

No missing source bytes and no digest mismatches occurred for the port-byte subset.

## Explicit non-closure

Runtime closure remains absent:

- executor bytes: round-1 pinned bytes unavailable; round-2 has no historical executor pin;
- z3 runtime bytes: no historical byte/digest pin;
- vacuity witness raw values: absent and not inferable from outcomes;
- invocation contract: not established.

Therefore these artifacts cannot be used as original exact replay sidecars. They only preserve a digest-verified port-byte compatibility subset for future explicitly labeled diagnostic analysis.

## Validation

7 targeted tests cover the committed round-1/2 manifests, byte-inventory digest agreement, synthetic successful reconstruction, digest mismatch fail-closed behavior, missing source fail-closed behavior, and path traversal rejection.
