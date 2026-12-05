# Round-6 five-run consumer machinery impact audit

Date: 2026-12-05
Status: pre-machinery audit; no round-6 implementation or generation input is established

## Boundary

This audit checks whether consumer machinery hardcodes the current three-run shape or fixed row counts. It does not inspect or use round-5 semantic measurement outcomes and does not claim correctness, adequacy, approval, detection, resolution, separation, semantic equivalence, or readiness of round-6 machinery.

## Finding summary

| area | current shape | five-run impact | required action |
|---|---|---|---|
| row identity parsing | validators generally derive `id/runN` dynamically and accept multi-digit run numbers | low | keep regression coverage for run4/run5-shaped synthetic rows before round-6 validation |
| compatibility registry | explicit producer revision allowlist; round-6 revision absent by design | high | add round-6 producer revision only after freeze/pre-registration, never pre-accept |
| stage-1 decision-table replay | derives measured rows from report/plan bytes; no fixed 3-run loop found | low | no row-count logic change expected; validate against round-6 fixture after freeze |
| stage-2 deterministic artifact replay | derives rows/artifacts from row evidence and sidecar coverage | low/medium | verify vacuity/retention/row-evidence closure for all 5 runs once schema is known |
| stage-3 report reconstruction | derives rows from reports and reconstructed deterministic fields | low | no run-count logic change expected |
| stage-5 composed-report consistency | regex accepts multi-digit run numbers and slash-separated lists; row counts recomputed | low/medium | validate any round-6 report format/schema evolution before assuming compatibility |
| exact executor replay | iterates measured rows supplied by plan/manifest rather than fixed run count | low | exact coverage must include all adopted/refused rows under the round-6 accounting rule |
| validator regression fixture | intentionally hardcodes historical per-round row counts 26/20/26/34/31 | medium | do not generalize these counts to round-6; add a separate round-6 fixture only after consumer verification closes |
| tests | many tests assert historical round-specific counts | low | acceptable as versioned regression fixtures; add new tests rather than rewriting history |

## Detailed observations

1. **No central 3-run constant was found** in the consumer validators inspected. Row identities are mostly built from `cohort_key.run` or parsed from digest-pinned report rows.
2. **Run-number syntax is not inherently blocked**: current regular expressions accept one or more digits, so `run4` and `run5` are structurally representable.
3. **The compatibility boundary is revision-based, not row-count-based**. Unknown producer revisions fail closed regardless of whether the row shape otherwise parses.
4. **The regression fixture is intentionally historical**. Its hardcoded counts are a safety net for rounds 1-5 and must not become an implicit round-6 expectation.
5. **Exact replay correctness depends on sidecar coverage, not row count**. A five-run round changes only the expected key set; missing run4/run5 sidecar entries must fail closed through coverage mismatch.
6. **Stage-5 is format-sensitive rather than count-sensitive**. It tolerates multi-digit runs, but any new tier columns, semantic-copy tables, or changed report prose require a new compatibility validation profile.

## Required adaptation list after round-6 machinery is frozen

Priority order:

1. Add the exact round-6 producer machinery revision to `iteration2_producer_compatibility.py` only after freeze, with an explicit validation-profile decision.
2. Create synthetic round-6-shaped fixtures containing `run4`/`run5` rows before using real round-6 outcomes.
3. Validate stage-1/stage-3 on the synthetic five-run fixture.
4. Validate sidecar/exact-replay coverage rejects missing run4/run5 entries and accepts a complete synthetic closure.
5. Extend or version stage-5 validation if the report gains semantic-copy tier columns or direct-copy-prohibition prose.
6. Extend the cross-round regression fixture only after round-6 consumer validation has closed; never write expected results before measurement.
7. Record any newly introduced refusal/direct-copy rejection accounting as a versioned compatibility feature, not as a silent schema mutation.

## Conclusion

Current consumer machinery appears structurally row-count-generic for the three-to-five-run change, but round-6 remains not ready by design until the producer revision and schema/profile decisions are frozen and compatibility entries/tests are added. This audit is not a pre-acceptance of round-6.
