# Independent consumer re-check: deterministic multi-round replacement measurement

consumer-pilot#81 — re-checks the mumei-agent#1594/#1595 deterministic multi-round replacement-iteration measurement evidence pack consumer-side, from first principles, without executing or importing producer code.

## What is consumed

`evidence/multi-round-measurement/` vendors, byte-for-byte at producer commit `a4b8976591206cf83ac2e6484e6277b03cfb37ff` (mumei-agent develop after #1595 merged):

- `fixtures/multi_round_measurement_fixture.json` — the digest-pinned deterministic input
- `docs/analysis/2026-12-04-multi-round-fixture-measurement.md` — the producer's analysis document (read as untrusted producer claims, never as consumer truth)
- `measurement-output/report.json` + `measurement-output/committed-drafts/*` — the deterministic regeneration of `scripts/run_multi_round_fixture_measurement.py` at that commit over the vendored fixture. This is execution provenance: the outputs are reproducible by anyone with the producer checkout at that commit, and the report pins the fixture digest so the input binding is machine-checkable.
- `PINNED_SOURCE.json` — the vendoring record with per-file sha256/bytes; integrity is validated fail-closed before any content check.

## What the re-check independently establishes

`scripts/recheck_multi_round_measurement.py` recomputes, never trusts:

1. **Input binding** — `input_digests.fixture_sha256` inside the report must match the vendored fixture bytes re-hashed consumer-side.
2. **Lineage anchors** — v1's `parent_draft_sha256` must equal the series `initial_draft_sha256` anchor; each committed version's parent must bind the previously committed digest; a version committed twice is a lineage violation. The v0 artifact bytes on disk must hash to the anchor — the anchor is binding, not decoration.
3. **Accounting partition recount** — infrastructure outcomes (`backend_failure`, `malformed_or_schema_invalid_output`, non-completed validations) are recounted from round-level data and compared against producer totals; semantic totals are recounted likewise; no outcome key may appear in two partitions.
4. **Burden coverage consistency** — sparse burden must never present as a complete established series: `burden_established` is cross-checked against per-version presence ground truth, `missing_versions` in the coverage block must match the per-version absence independently derived, presented series length must match the numeric count, and any decrease across the presented series is flagged.
5. **Artifact references** — stable relative paths only (no absolute/escape), referenced bytes present, sha256 binding exact, no duplicate paths (overwrite collapses distinct versions).
6. **Sibling burden separation** — any key presenting a combined/summed process+draft burden is fabrication and fails the check.
7. **Evidence-absence honesty** — escape/witness applicability entries must not claim produced evidence in a deterministic replay pack; series self-validation problems must be machine-visible, never assumed clean; forbidden positive claims (`approved`/`correct`/`adopted`/…) are scanned across the report blob.

The vendored pack currently re-checks **established** with zero problems across all six measurement rows. The honest sparse-burden row is explicitly confirmed *not* flagged — the checker must detect lies, not honesty.

## What this does NOT establish

- approval, correctness, defect detection, semantic equivalence, live-backend behavior, specification adequacy — listed machine-readably in `never_established`
- verifier reproduction: the pack replays validation outcomes deterministically, so there is nothing verifier-side to reproduce — recorded as a limitation, never silently assumed
- producer implementation correctness beyond what round-level data establishes: the consumer cross-checks structure and arithmetic, it does not re-execute `measure_series`
- fixture realism: the fixture is hand-authored to exercise stop rules, not benchmark-derived

## Reproducing

```
python3 scripts/recheck_multi_round_measurement.py          # human summary, exit 1 on any problem
python3 scripts/recheck_multi_round_measurement.py --json   # machine-readable consumer report
```

Refreshing the vendored pack: check out mumei-agent at the target commit, run the measurement script over the committed fixture, copy outputs into `measurement-output/`, update fixture/doc copies, regenerate `PINNED_SOURCE.json` with per-file digests, and record the new producer commit. Never edit vendored bytes in place without updating the pin — the integrity check fails closed on divergence.

## Negative-test coverage

33 tests in `tests/test_recheck_multi_round_measurement.py`, each mutating real vendored evidence and asserting the specific detection: pin digest/file integrity, fixture digest mismatch, stale schemas, lineage gap/anchor break/double-commit, infrastructure and semantic recount mismatch, partition double-counting, sparse-as-complete burden, coverage lies, burden decrease, missing/corrupted/duplicate/escaping artifact references, validator claims without evidence, summed burden keys, fabricated additive evidence, forbidden positive claims, plus CLI end-to-end. CI runs them in `consumer-semantics.yml`.
