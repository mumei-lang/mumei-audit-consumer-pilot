# Benchmark remeasurement consumer re-check runbook

Date: 2026-12-06. Scope: consumer preparation for the producer-side Lane C LLM-mode specimen audit remeasurement and the `llm-contract` contract-benchmark remeasurement. This runbook is procedural evidence machinery only. It is not measurement truth, detection quality, correctness, approval, or outcome-quality evidence.

## Current pre-publish baseline check

The preparation bundle is vendored byte-for-byte under `evidence/benchmark-recheck-preparation/` from `mumei-lang/mumei-demo` commit `45a65d5bafeea090d56573a76da8eb1b27880129` and is validated by `scripts/validate_benchmark_baseline_precheck.py` against `metrics/benchmark-baseline-precheck/v0.json`.

Observed consistency inventory:

| baseline item | pre-check result |
|---|---|
| Lane C LLM detected | `12/171`, consistent across `docs/BENCHMARKS.md`, `specimens/AUDIT_SUMMARY_WITH_LLM.md`, and `specimens/README.md` |
| Lane C fixed-specimen alarms | `211` legacy false alarms in `212` findings; all `16/16` fixed specimens have alarms |
| `llm-contract` false acceptance | raw per-run counts `[5,4,4]`; mean `13/3 = 4.333333333333333` per 71 cases, consistent with the `4 (4–5)` table row |
| planted-defect immutability | `not_established` in this preparation bundle because the full specimen corpus bytes are not vendored |

These are consistency checks over recorded evidence, not confirmation that the original measurements were correct.

## Inputs required from producer publish

Do not begin re-checking until the producer publishes all of the following as immutable bytes or digest-pinned references:

1. analysis document for each measurement;
2. raw Lane C output files, including per-specimen audit outputs and the runner summary/manifest;
3. raw `llm-contract` output JSON for all three runs;
4. exact full-length tool commits, not only prefixes: Core `fb5b4652...`, Agent `3cd149c4...`, and the Demo measurement commit/pin;
5. exact model identity and provider configuration needed for interpretation (`openai/gpt-6-luna` for the announced runs);
6. specimen corpus manifest or digest-pinned corpus bytes sufficient to test planted-defect immutability;
7. producer environment notes that affect evidence availability (for example sibling checkout presence), recorded as environment facts rather than silently missing evidence.

If any input is absent, record the affected re-check step as `not_established`; do not substitute synthetic fixtures.

## Step 1 — pin identity verification

1. Resolve the announced prefixes `fb5b4652` and `3cd149c4` to full commits in `mumei-lang/mumei` and `mumei-lang/mumei-agent` respectively. If ambiguous or unreachable, stop as `not_established`.
2. Confirm the producer measurement commit in `mumei-lang/mumei-demo` is an ancestor of the published evidence commit or exactly the published pin.
3. Vendor raw output bytes byte-for-byte into a new consumer evidence directory. Record repo, commit, path, sha256, byte count, and git blob sha for every file.
4. Recompute every digest from the vendored bytes. Any mismatch is a producer evidence-chain defect, not a measurement result.

## Step 2 — Lane C independent aggregation

From the vendored raw per-specimen outputs, without importing or executing producer code:

1. enumerate the 16 specimen directories and 171 planted defects from the pinned corpus manifest;
2. recompute detection only with the documented matcher rule: file, function, and defect category must all match;
3. recompute detected count, detected-or-flagged count, per-language totals, and overall `x/171` values;
4. recompute fixed-code findings, legacy false alarms, code-evidence false alarms, cross-validation spec diagnostics, spec-health issues, and defects still reported;
5. compare the independent aggregates with the producer analysis document and runner summary;
6. compare numerically against the pre-P0 baseline `12/171` detected and `211` fixed-code legacy false alarms; report deltas and unchanged/moved counts separately;
7. verify that specimen source bytes and planted-defect metadata are unchanged from the pinned corpus. Any mutation makes detection comparisons `not_established` unless explicitly versioned.

Do not treat precision ranges or runner labels as fresh human adjudication. Unreviewed findings remain unreviewed.

## Step 3 — contract benchmark independent aggregation

From the vendored raw `llm-contract` JSON:

1. verify exactly three runs and 71 cases per run;
2. recompute per-run buggy outcome counts; false acceptance is exactly `buggy.outcome == "proven"`;
3. recompute per-run fixed outcome counts; false positive is exactly `fixed.outcome == "refuted"`;
4. recompute mean false acceptance per 71 and compare with the announced baseline `4.33/71` (mean) and the recorded table form `4 (4–5)`;
5. recompute case-level moved rows by case id and run index; do not collapse environment failure, unsupported, inconclusive, or budget exhaustion into false acceptance or correct rejection;
6. compare vacuity-control pass counts and certificate/recheck claims only when the corresponding raw evidence is vendored; otherwise keep them `not_established`;
7. verify that result JSON digests referenced by the analysis document match vendored bytes exactly.

## Step 4 — cross-measurement reporting

The final consumer report must separate:

- independently recomputed structural/digest facts;
- producer-declared environment and execution facts;
- unavailable or `not_established` evidence;
- numeric comparison with the pre-P0 baseline.

It must not combine Lane C detection and contract-benchmark false acceptance into a scalar score, must not claim implementation correctness or measurement truth, and must not interpret improvement or regression as outcome quality. Any discrepancy is reported as producer-evidence inconsistency, validator limitation, missing evidence, or measurement-change candidate only after the byte-level checks above distinguish those classes.
