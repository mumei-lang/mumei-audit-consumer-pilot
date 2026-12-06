# Suppression provenance phase 2 coverage

This note records the consumer-side coverage expansion for suppression provenance.

## Result

All suppression-governance entries present in the consumer-vendored T7 evidence are now indexed by `evidence/suppression-provenance-coverage/v0.json`: eight suppression decisions across T7 second through fifth, representing two unique finding fingerprints. The index is recomputed fail-closed from the source artifact bytes by `scripts/validate_suppression_provenance_coverage.py`.

## Honest limitation

T7 first has no vendored `raw/suppression-governance.json`. More importantly, the original historical rationale evidence for all eight represented decisions is absent. The entries therefore remain `represented_missing_original_rationale` with `rationale_evidence_state: not_established`; this coverage artifact does not reconstruct or invent those rationales.

## v0.7.4 readiness interpretation

The suppression-provenance element remains `partial`. Coverage structure is now complete for available suppression records, but complete provenance is not established because original rationale evidence is unavailable. This is structural provenance coverage only, never correctness, justification, defect truth, approval, or outcome-quality evidence.
