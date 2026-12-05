# Iteration-2 replay sidecar v0

`scripts/validate_iteration2_replay_sidecar.py` validates `mumei-audit-consumer-pilot.iteration2-replay-sidecar/v0` input closures before any exact-binary replay. It checks exact schema keys, strict JSON, root-confined byte resolution, sha256/byte-count recomputation, duplicate executor inputs, and the fixed sandboxed invocation/platform contract.

The validator proves only input-closure integrity. It does not execute the verifier and does not establish correctness, adequacy, approval, resolution, separation, detection, semantic equivalence, build provenance, or measurement outcome correctness. Missing or mismatched executor, port, witness, invocation, or platform evidence is `not_established`.
