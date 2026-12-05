# Full measurement replay design — independent decision-table re-execution

Date: 2026-12-05
Status: consumer-side design analysis; not correctness, adequacy, approval, live-defect-detection, resolution, separation, verifier-correctness, build-provenance, or semantic-equivalence evidence

## Purpose

Round-3 exact replay established a narrow fact: pinned rendered inputs and pinned executor/runtime bytes reproduce recorded raw verifier transcripts. That is transcript replay.

It is not yet full measurement replay. Full measurement replay means the consumer independently recomputes the measurement machinery's row-level decision chain:

```text
candidate + baseline labels + port/witness/control inputs
→ substitution and evaluator intermediate artifacts
→ verifier outcome extraction
→ operational-failure/vacuity state
→ frozen decision-table state
→ row classification
→ cohort aggregation and refusal-aware coverage accounting
```

The consumer question is not only “do the transcripts reproduce?” but “were the recorded classifications exactly the mechanical result of applying the frozen decision table and declared evaluator procedures to the pinned inputs?”

## Evidence boundary

A successful full measurement replay would establish only mechanical/evidence consistency:

- the pinned inputs cover exactly the measured rows;
- artifact digests and schemas match;
- evaluator intermediate artifacts can be recomputed under the declared bounded procedures;
- verifier outcome extraction and operational-failure state match the row records;
- the frozen decision table yields the recorded classifications;
- cohort totals and generation-refused accounting match.

It would **not** establish measurement correctness, verifier correctness, implementation correctness, semantic correctness, adequacy, approval, live defect detection, false-acceptance resolution in the real world, correct-behavior retention in the real world, separation, or semantic equivalence. Classification names such as `false_acceptance_resolution` remain measurement taxonomy labels applied by a frozen table; successful recomputation does not upgrade them into external truth.

## Distinction from exact transcript replay

| Lane | Inputs | Question answered | What it does not answer |
|---|---|---|---|
| exact transcript replay | rendered `.mm` bytes, executor/runtime bytes, invocation/platform contract, recorded raw transcripts | do pinned bytes reproduce the recorded raw verifier JSON transcript exactly? | whether substitution, evaluator artifacts, outcome extraction, decision-table application, or aggregation were correct |
| decision-table replay | frozen plan decision table plus row-level baseline/post/operational/vacuity fields | does mechanical precedence evaluation yield the recorded classification? | whether row input fields were correctly derived from artifacts |
| full measurement replay | all measurement input closure plus intermediate/output artifacts | does the entire declared mechanical chain reproduce the row classifications and cohort accounting? | correctness/adequacy/approval/semantic equivalence of the underlying verification or migration |

Thus transcript agreement is necessary for the executor-dependent portion of full replay but is not sufficient. Conversely, a decision-table mismatch can exist even when transcripts replay exactly: the bytes may reproduce while the producer applied the wrong precedence, stale baseline label, wrong cohort denominator, or inconsistent refusal accounting.

## Required input closure

Full measurement replay requires the following closure. Every byte input needs sha256 and byte_count where transport or archive integrity matters; every JSON input needs strict duplicate-key/non-finite-number rejection and exact schema validation.

### 1. Frozen plan and classification machinery

- exact `plan.json` bytes and independently recomputed plan digest;
- exact classification decision table, including precedence, role, condition vocabulary, catchall, and prohibited merged-field rules;
- cohort keys, denominators, baseline labels, baseline-label row mapping, and baseline composition;
- candidate-generation pins, including manifest, policy document, refusals artifact, and exact adopted/refused partition;
- measurement executor pin.

The consumer must implement precedence evaluation independently. Importing or executing the producer validator/measurement code is not independent re-execution.

### 2. Candidate and generation-accounting inputs

- candidate manifest bytes;
- every adopted candidate artifact bytes;
- refusals artifact bytes;
- policy document bytes;
- exact disjoint coverage rule: adopted rows and generation-refused rows partition the frozen plan row set.

These inputs are needed even though generation correctness itself is out of scope. They identify the exact candidate bytes whose measurement behavior is being replayed.

### 3. Baseline measurement inputs

- baseline iteration-1 artifact bytes;
- baseline artifact schema validation;
- digest equality with every cohort baseline-label binding;
- row mapping exactness for each cohort;
- baseline labels copied into rows only as verbatim references, never re-derived from outcome pairs.

### 4. Port and substitution inputs

- source `buggy.mm`/`fixed.mm` bytes for every measured defect;
- iteration-1 port digest pins;
- candidate atom/requires/ensures/params/types/struct definitions;
- an independently specified substitution algorithm;
- substitution invariance rule: bytes outside the replaced requires/ensures regions must remain unchanged;
- rendered buggy/fixed digest comparison rule.

The substitution algorithm must be a frozen behavioral specification, not merely “whatever the producer script does.” Otherwise consumer reimplementation cannot distinguish producer logic error from consumer implementation divergence.

### 5. Witness and evaluator inputs

For baseline witness retention:

- baseline defect witness manifest bytes;
- referenced per-defect witness replay bytes;
- witness provenance classification vocabulary;
- candidate params/types/requires bytes;
- bounded expression-fragment grammar, typing rules, integer ranges, truncating division/modulo semantics, boolean/integer separation, and fail-closed unknown/not-established rules.

For direct requires-witness vacuity control:

- candidate bytes;
- executor/runtime closure;
- exact control-spec construction rule;
- exact witness-output surface contract;
- extraction and provenance-completeness rules;
- bounded replay semantics;
- verdict vocabulary and disjointness from retention vocabulary.

### 6. Executor/runtime/invocation closure

- pinned executor binary bytes, executable mode, version and source-commit declaration;
- dynamic runtime library closure, including exact `libz3` bytes/link name/loader environment;
- platform statement limited to the declared OS/arch/libc profile;
- exact argv order, working-directory, timeout, stdout format, `HOME`/cache isolation, and environment isolation rules;
- operational failure taxonomy mapping verifier transport/environment/budget failures to measurement state.

This is already required for transcript replay; full replay additionally needs the invocation contract for evaluator-generated control specifications, not only row verification.

### 7. Intermediate and output artifacts

For each measured row:

- vacuity evaluator artifact bytes;
- retention evaluator artifact bytes;
- row-evidence artifact bytes containing rendered digests and raw verifier transcript objects;
- report row fields and evidence-artifact references;
- cohort report bytes;
- measurement manifest and artifact access log.

These are both outputs to reproduce and reference evidence for staged validation. The consumer must distinguish digest agreement with producer artifacts from independent recomputation of their contents.

### 8. Serialization and comparison contract

Byte-identical reproduction requires an exact JSON serialization contract: key ordering, whitespace/separators, Unicode escaping, newline policy, number representation, and file naming. If that contract is absent, the consumer can still perform semantic recomputation but cannot claim byte-identical artifact reproduction.

This distinction must be explicit in results:

- **semantic measurement replay**: recomputed JSON objects equal the recorded objects under schema-normalized comparison;
- **byte-exact artifact reproduction**: recomputed serialization bytes match producer artifact digests exactly.

## Round-3 inventory

Independent inventory of the accepted round-3 final bundle and replay sidecar v2 shows the following current state.

### Already present in the final bundle

- 26 measured rows across 4 cohorts: training 9, auxiliary 7, confirmatory 5, held_out 5;
- 12 distinct measured defects;
- 26 candidate artifact files;
- exact candidate manifest, refusals artifact, and policy document;
- frozen plan containing the decision table, row coverage, labels, bindings, generation-refusal accounting, and executor pin;
- baseline report input at `iteration2/round3/baseline_report_round3.json`;
- 26 vacuity artifacts;
- 26 retention artifacts;
- 26 row-evidence artifacts;
- cohort measurement reports;
- measurement manifest with artifact access log;
- report evidence references resolve inside the bundle and their recorded sha256 values match the referenced bytes.

### Already present in replay sidecar v2

- executor binary bytes;
- pinned Z3 runtime bytes;
- 12 defect port directories with `buggy.mm` and `fixed.mm`;
- baseline defect witness manifest;
- 12 per-defect witness replay inputs;
- sidecar manifest and invocation/platform/binding metadata;
- runtime closure sufficient for the previously demonstrated 26/26 exact transcript replay under controlled loader resolution.

### Missing or not yet closed for full measurement replay

1. **Independent evaluator specification**: the retention/vacuity evaluator semantics exist in producer scripts, but round-3 packaging does not freeze a consumer-oriented behavioral specification sufficient for independent reimplementation and conformance testing.
2. **Control-spec construction contract**: the exact transformation from candidate bytes into the vacuity control specification is not yet pinned as a standalone consumer-verifiable contract.
3. **Outcome-extraction contract**: the mapping from raw verifier transcript fields and operational failure kinds into `post_replacement_*` and `operational_failure` is implicit in producer machinery, not frozen as a standalone input.
4. **Serialization contract**: artifact bytes exist, but the exact byte-level JSON serialization rules needed for byte-identical reproduction are not independently specified.
5. **Substitution behavioral specification**: port substitution and invariance rules are visible in producer code but not yet packaged as a versioned frozen contract with positive/negative conformance cases.
6. **End-to-end report/manifest reproduction rules**: aggregation, access-log ordering/scope, actor/timestamp handling, and report-file naming are not yet specified tightly enough for full byte-level reproduction.
7. **Consumer implementation**: no consumer-side independent implementation of this full chain exists yet. Current consumer validation verifies schemas, digests, refusal-aware coverage, and replay-sidecar properties; it does not recompute the measurement decision chain.

These gaps are specification/implementation gaps, not evidence that round-3 measurement is wrong.

## Minimum increment design

Coverage should expand in stages, each with a separate machine-readable result and fail-closed problems list.

### Stage 0 — closure inventory validator

Implement a consumer validator that checks only input/output closure:

- all bundle/sidecar digests and byte counts;
- exact measured-row coverage;
- evidence reference resolution;
- adopted/refused exact partition;
- candidate/artifact/report schema validity;
- sidecar runtime/invocation completeness;
- missing inputs reported as `missing_evidence`.

This stage answers “is replayable closure present?” and nothing stronger.

### Stage 1 — decision-table reapplication

Input: frozen plan plus report row fields.

For every row, construct the decision state:

- `solver_operational_failure` from `operational_failure is not None`;
- `vacuity_control_failure` from the vacuity verdict failure vocabulary;
- baseline false-acceptance/correctness booleans verbatim from the row reference;
- `post_buggy` true iff post-replacement buggy outcome is `refuted`;
- `post_fixed` true iff post-replacement fixed outcome is `proven`.

Apply precedence-sorted rules independently and compare the recorded classification. Also recompute cohort aggregation and generation-refused accounting.

This catches wrong table application, stale labels, denominator drift, and classification transcription errors. It does not validate derivation of the row fields.

### Stage 2 — row-field extraction consistency

Input: stage-1 inputs plus row-evidence artifacts.

Recompute:

- raw transcript outcome/status/failure-kind extraction;
- `seconds` exclusion normalization;
- operational-failure mapping;
- post-replacement buggy/fixed outcomes;
- vacuity/retention artifact digest and verdict transcription into report rows;
- candidate artifact digest transcription;
- evidence artifact reference/digest lists.

This checks whether report rows faithfully transcribe the generated intermediate artifacts. It still does not recompute the intermediate artifacts themselves.

### Stage 3 — deterministic artifact recomputation

Input: candidate bytes, port bytes, witness bytes/manifest, baseline artifact, plan, and independently implemented evaluator semantics.

Recompute in order:

1. candidate shape validation;
2. substitution into buggy/fixed ports;
3. substitution invariance and rendered digests;
4. baseline witness retention artifacts using bounded arithmetic;
5. direct requires-witness control inputs and replay logic where executor output is supplied as pinned input rather than newly executed;
6. row-evidence object assembly up to transcript insertion.

Compare semantic objects first. Byte-exact comparison is optional until the serialization contract is frozen.

### Stage 4 — executor-dependent recomputation

Input: stage-3 artifacts plus executor/runtime/invocation closure.

Execute the pinned binary only after digest and closure validation:

- vacuity control-spec verification/witness extraction;
- rendered buggy verification;
- rendered fixed verification.

Compare normalized raw transcript objects and evaluator artifacts. Missing or unpinned runtime inputs are `missing_evidence`, never negative measurement evidence.

### Stage 5 — composed report and manifest replay

Reconstruct row ordering, cohort assignment, aggregation counts, generation-refused lists, artifact access-log entries, completion declaration shape, and report object structure.

This stage should initially target semantic equality. Byte-exact report/manifest reproduction should be attempted only after actor identity, timestamp policy, JSON serialization, file ordering, and access-log ordering are frozen. Declared timestamps and actor identity are metadata, not evidence of actual time or actor authenticity.

## Negative tests required for each implementation increment

At minimum:

- swapped decision-table precedence;
- missing catchall or catchall with non-empty conditions;
- false acceptance treated as correct behavior;
- `not_proven` laundered into `refuted`;
- operational failure ignored;
- vacuity failure promoted past the guard;
- stale baseline-label digest;
- row mapping missing one measured row;
- adopted/refused overlap;
- refused row included in measured denominator;
- vacuity/retention vocabulary laundering;
- artifact reference resolves but digest mismatches;
- transcript replay succeeds but classification does not match;
- JSON serialization differs while semantic object matches.

These tests prevent the implementation from becoming a producer-output copier.

## Independence rule

Consumer reimplementation may read producer source as a reference for writing a specification, but must not import or execute producer modules during validation. The conformance target should be a versioned behavioral contract plus negative tests. Where no such contract exists, the honest result is `not_established` for that stage, not silent adoption of producer behavior.

## Acceptance criterion for “full measurement replay”

The phrase should be used only when all stages pass for every measured row in the accepted bundle:

- exact input closure present;
- exact transcript replay passes under pinned runtime;
- evaluator artifacts independently recomputed;
- row-field extraction matches;
- decision-table reapplication matches;
- cohort aggregation and refusal accounting match;
- all problems lists empty.

If only stages 1-2 pass, the result must be called **decision/evidence consistency replay**, not full measurement replay. If only transcript replay passes, it remains **exact transcript replay**.

## Round-4 producer requirements implied by this design

Round-4 packaging should add a versioned measurement-replay contract containing:

1. substitution algorithm and invariance rules;
2. bounded evaluator grammar/typing/arithmetic semantics;
3. control-spec construction algorithm;
4. outcome/failure extraction mapping;
5. JSON canonical serialization rules;
6. row/cohort/access-log/report assembly rules;
7. positive/negative conformance vectors;
8. explicit semantic-vs-byte-exact comparison mode.

Without these, consumers can verify substantial consistency but cannot honestly claim full independent measurement replay.
