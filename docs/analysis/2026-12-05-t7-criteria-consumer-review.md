# T7 adoption criteria — consumer-side verifiability review

Date: 2026-12-05
Status: consumer-side review of the T7 design in `mumei-demo`; not adoption approval, correctness, adequacy, semantic-equivalence, or consumer-outcome evidence

## Scope

This note reviews the C1-C7 honest evidence criteria proposed in `mumei-demo/docs/analysis/2026-12-05-t7-real-consumer-adoption-verification-design.md`. The question is narrow: as the first real-consumer surface, what can this repository independently verify, what is only partially verifiable, and what is missing before C1-C7 can be used as machine-checkable adoption evidence?

This review does not score any adoption. It does not claim that satisfying C1-C7 would improve consumer code, prove migration correctness, or establish semantic equivalence.

## Overall assessment

C1-C7 are directionally sound as path-coherence criteria. They correctly avoid treating zero findings, universal adoption, speed, or defect absence as success. Their strongest shared feature is that they require contemporaneous artifacts rather than reconstructed narratives.

They are not yet uniformly consumer-verifiable:

- C3, C4, and C7 can become strong machine-checkable criteria if their artifact schemas and count/binding rules are made explicit.
- C1 and C5 are partially verifiable, but timestamps and cadence history alone are weaker than the design implies unless bound to exact artifact digests and repository/CI context.
- C2 and C6 depend on self-reported reviewer-time and friction records. Those records are valuable but are not independently verifiable evidence of what the reviewer actually did or understood.
- The criteria do not yet close provenance, non-adoption honesty, supersession, evidence-boundary acknowledgment, or operator-independence gaps.

The design's own warning is correct: these criteria measure whether the adoption path coherently executed, not whether adoption produced a desirable engineering outcome.

## Criterion-by-criterion assessment

| Criterion | Consumer verifiability | Main gap | Recommended strengthening |
|---|---|---|---|
| C1 gate consumption precedes review effort | partial | a timestamp proves access ordering at most, not reading comprehension or correct use | bind the exact gate artifact digest, producer/tool revision, review-start record, and candidate-set digest; record if order was intentionally inverted |
| C2 machine/human partition respected | weak/not currently measurable | reviewer-time logs are self-reported and cannot prove absence of duplicated mechanical work | make mechanical verification outputs machine-addressable; measure whether reviewers re-ran only documented judgment steps; keep self-reported time as friction data, not proof |
| C3 explicit disposition for every candidate | strong potential | needs exact schema and count-consistency rule | require disjoint exhaustive coverage of candidate identifiers, stable disposition vocabulary, rationale presence, and digest binding to the candidate list |
| C4 adopted `.mm` freshly verified in consumer tree | strong potential | verification outputs must be bound to exact post-edit bytes and environment | require input digest, verifier/version/pin, invocation context, output digest, timestamp/CI run, and post-adoption tree revision binding |
| C5 post-adoption cadence operates | partial | a few retained runs do not prove an ongoing cadence; absence of later runs may reflect repo inactivity rather than failure | require a machine-readable cadence declaration plus evidence windows, drift/pin triggers, and explicit zero-activity interpretation |
| C6 friction/reviewer time recorded | valuable but weak as verification | honest self-report cannot be independently recomputed; incentives favor understatement | treat as required qualitative operational data with schema/completeness checks, not as verified fact; pre-register required fields |
| C7 suppressions/reversals governance-recorded | strong potential for present events, weak for absence | no records can mean no suppressions or missing records | require an explicit zero-suppression attestation per scoring window plus event log when events exist |

## Detailed review

### C1 — gate consumption precedes review effort

The criterion detects a real misuse mode: reviewing candidates against a stale or manual-only gate. It is worth retaining.

As written, however, ordering evidence is easy to overread. A gate file opened before review does not establish that the reviewer used it correctly. Conversely, reviewing first is not inherently incoherent if the record states that ordering. Consumer verification should therefore score only the narrower factual claim: whether a digest-identified gate artifact was accessed/recorded before the first candidate disposition, or whether deviation was explicitly recorded.

Missing machine-checkable fields:

- gate artifact sha256 and byte count;
- candidate-list digest derived from the same artifact;
- producer/tool revision and generation timestamp if available;
- review record schema version;
- explicit ordering flag: `gate_first`, `review_first_disclosed`, or `unknown`.

### C2 — machine-verified/human-judgment partition respected

This is the least verifiable criterion. Even with B5 logging, elapsed time cannot prove what cognitive work occurred. A reviewer may spend little time in section 1 because they trusted the tooling blindly, or may spend time there for legitimate audit reasons.

The consumer can machine-check a narrower proxy:

- artifact-verifier outputs exist and are digest-bound;
- reviewer did not manually alter mechanical verification outputs;
- review rationale references judgment sections rather than re-deriving hashes;
- tool invocation logs do not show ad hoc verifier reruns outside the prescribed path.

Reviewer time should remain friction/operational evidence, not evidence that the epistemic partition was understood.

### C3 — explicit disposition completeness

This is the most naturally machine-verifiable criterion. It mirrors the refusal-aware exact-coverage principle already used in iteration-2 validation: categories must be disjoint and exhaustive over a frozen input set.

The adoption manifest should make the rule exact:

1. parse the candidate list from a digest-identified artifact;
2. parse exactly one disposition per candidate identifier;
3. reject unknown identifiers, duplicate identifiers, missing rationale, and extra candidates;
4. treat `defer` as a valid disposition only with revisit/expiry conditions;
5. reject invented disposition categories.

This can be scored by consumer tooling without judging whether the chosen disposition was wise.

### C4 — fresh consumer-tree verification

This criterion is essential and can be strong. Generated artifact verification cannot transfer to edited bytes in a different tree. The consumer verification record must be produced after adoption edits and must bind exact input bytes.

Minimum machine-checkable fields:

- adopted `.mm` path and sha256/byte_count;
- consumer repository and commit/tree revision;
- verifier binary/version/source pin where available;
- invocation arguments and working-directory contract;
- verification stdout/report digest;
- CI run or local execution record;
- explicit non-claims copied from the evidence contract.

Without this binding, a green check mark can accidentally refer to pre-edit generated bytes, stale inputs, or a different verifier resolution.

### C5 — cadence operation

Cadence evidence is necessary to detect single-shot adoption, but it needs careful interpretation. No re-verification during a quiet period may be correct when the pinned inputs did not change. Conversely, frequent green runs do not prove drift response unless pin-upgrade and host-source-change triggers are represented.

Consumer verification should distinguish:

- per-change verification triggered by relevant path/revision changes;
- periodic re-verification as a staleness control;
- pin-upgrade verification;
- drift-response verification;
- intentional zero-event windows.

The scoring unit should be trigger coverage, not merely count of green workflow runs.

### C6 — friction and reviewer-time data

This criterion is necessary for program learning. It should remain first-class data, but it should not be described as independently verified evidence. Consumer tooling can validate schema completeness, timestamps, required fields, and internal consistency. It cannot verify the truth of self-reported effort or friction.

Recommended scoring language:

- `recorded` when complete fields exist;
- `incomplete` when fields are missing;
- `not_measurable` when instrumentation does not exist;
- never `verified` in the same sense as digest/artifact checks.

This distinction protects the criterion from laundering self-report into independent evidence.

### C7 — suppression/reversal governance

Governance records are important because baseline suppression can hide real defects as policy. Present-event records can be machine-checked for references, rationale, approver/reviewer fields, dates, and reversal linkage.

Absence is the hard case. A log with no rows is not evidence that no suppression occurred. The adoption evidence pack needs an explicit signed/recorded zero-event attestation for each scoring window, plus a reconciliation against the active baseline file digest. Otherwise missing rows and true zero events are indistinguishable.

## Missing criteria recommended before first scoring

The following additions are needed to make T7 scoring robust from the consumer perspective. They are proposed as C8-C12, not as retroactive amendments to already registered C1-C7.

### C8 — exact provenance and configuration binding

Every scored artifact should bind:

- consumer repository and revision;
- relevant host-source paths/digests;
- mumei tool/action/agent pins;
- audit/migration artifact digests;
- workflow or execution environment identifiers where available.

Without this, evidence may be internally coherent but attached to the wrong tree or tool generation.

### C9 — negative and non-adoption outcomes preserved

A coherent path includes rejected candidates, failed verification, abandoned attempts, unresolved findings, and partial adoption. The scoring artifact must preserve these as first-class outcomes. Otherwise the path can appear successful because unfavorable evidence was omitted.

This should explicitly reject the inference that all-reject means failure and all-adopt means success.

### C10 — supersession and correction discipline

Corrections must supersede rather than rewrite records. If a gate, candidate list, adoption manifest, verification output, or scoring result is corrected, the record must bind both digests and state the reason. This is the same discipline that prevented packaging corrections in iteration rounds from silently rewriting evidence history.

### C11 — evidence-boundary acknowledgment

The consumer should record that the adoption package does not establish semantic equivalence, host correctness, defect absence, adequacy, approval, or implementation correctness. This is not a ceremonial disclaimer: it prevents a successful path-coherence score from being reused as stronger downstream evidence.

The existing T3 evidence-menu checklist is a natural machine-checkable mechanism for this criterion.

### C12 — operator independence and intervention disclosure

The first real-consumer execution is likely to receive help from producer-side operators. That help is not invalidating, but it must be visible. Records should distinguish consumer-independent actions, producer-assisted actions, and producer-performed actions. Without this, C1-C7 may measure orchestration support rather than consumer adoption usability.

## Machine-checkability priority

Recommended implementation priority for consumer tooling:

1. C3 disposition coverage validator;
2. C4 fresh-verification binding validator;
3. C7 suppression/reversal/zero-event reconciliation;
4. C8 provenance/configuration manifest validation;
5. C10 supersession-chain validation;
6. C11 evidence-menu/checklist integration;
7. partial C1/C5 consistency checks;
8. schema-only completeness checks for C2/C6, explicitly not truth verification.

This ordering favors criteria where consumer recomputation can be strong and avoids pretending that self-reported process data has the same evidence class as digest-bound artifact validation.

## Required pre-registration change

Before the first real-consumer execution, the scoring sheet should state, per criterion:

- artifact schema/version;
- exact required fields;
- digest/count/binding rules;
- terminal states (`established`, `not_established`, `not_measurable`, `not_applicable`);
- whether the evidence is machine-verified, self-reported, or producer-declared;
- explicit non-claims.

Without that registration, later artifact collection can unintentionally fit the evidence to the desired outcome.

## Conclusion

C1-C7 are a useful foundation but not yet a sufficient consumer-verifiable adoption score. The strongest path is to implement the machine-checkable core around C3/C4/C7, add provenance/non-adoption/supersession/boundary/independence criteria, and keep time/friction records clearly classified as operational self-report. That preserves the design's central honesty: evidence of coherent path execution must not inflate into evidence of adoption success, correctness, approval, defect absence, or semantic equivalence.
