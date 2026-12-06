# Noise-reduction controlled remeasurement consumer re-check (2026-12-06)

Scope: independent evidence-availability and report-internal consistency inventory for mumei-agent noise-reduction remeasurement reports. This is finite structural evidence only, never correctness, noise-reduction adequacy, precision, recall, false-alarm-zero, approval, productivity, or outcome-quality evidence.

## Raw artifact digest pins

- vendored producer-doc pin list `evidence/noise-remeasurement-recheck/CONSUMER_PINLIST.sha256` sha256: `624417dab5f52d565ee089789510b3eb8875f4fd2482b2016e34584bfc5a5cf7`
- independent inventory artifact `metrics/noise-remeasurement-recheck/v0.json` sha256: `b842231a43464bb02d580a00c06c4a059896a710a0148d7658e11789c0c3c7cd`

The three producer report bytes are pinned and byte-checked.

## Result

All three independent row-level re-checks are `not_established` because the raw audit bytes are not durably published:

1. post-noise-batch zero-transition claim: producer-declared before/after hashes are internally consistent, but the underlying bytes are unavailable, so row/fingerprint equality cannot be independently recomputed.
2. type-context row-reduction claim: before/after `audit.json` hashes are listed, but bytes are unavailable, so row reductions and fingerprint transitions cannot be independently recomputed.
3. adoption-noise reduction remeasurement: the report does not provide raw audit artifact digest pins or bytes for the controlled lane outputs.

The reports reference local manifests such as `/home/ubuntu/remeasure8/artifact-hashes.json` and `/home/ubuntu/remeasure9/artifact-hashes.json`; absolute local paths and their hashes are not durable consumer evidence unless the referenced bytes are committed or otherwise byte-addressably published.

## Required producer evidence

Publish the per-lane/target `audit.json`, `audit.sarif`, `meta.json`, `stdout.txt`, `stderr.txt`, and full `artifact-hashes.json` bytes in a durable digest-pinned location, or explicitly mark these measurements non-byte-reproducible. Until then these noise-reduction measurements must not be treated as independently verified consumer evidence.
