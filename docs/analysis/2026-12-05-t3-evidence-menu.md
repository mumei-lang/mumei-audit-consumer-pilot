# T3 migration evidence menu

Date: 2026-12-05
Scope: adoption guidance only. This menu explains what migration users can reasonably use round-1/round-2 consumer-verified evidence for, and what decisions still require separate semantic or operational evidence.

## How to read the menu

`verified` in the iteration-2 consumer lanes is not a single general-purpose approval stamp. It is a bundle of narrower machine-checkable evidence classes. Migration users should select evidence by the decision they need to make, then check the trust boundary before relying on it.

The round-1 and round-2 real bundles are useful examples because both are consumer-verified real-shaped evidence. Round-1 verified on first pass. Round-2 first exposed two producer-side evidence defects and verified only after amendment; its final result therefore also exercises the consumer lane's negative path. Neither fact upgrades the semantic meaning of the evidence.

## Menu

| Adoption question | Evidence to use | What it supports | What it does not support |
|---|---|---|---|
| Is this the same evidence artifact that was frozen and reviewed? | `PINNED_SOURCE.json`, frozen plan digest, per-file sha256/byte counts, consumer digest re-execution results | Byte identity, strict reference resolution, tamper detection after packaging | Authorship, actor identity, timestamp truth, or honest packaging process |
| Is the evidence package structurally complete enough to interpret? | Schema exactness checks, role routing, required artifact presence, strict JSON validation | Rejecting malformed/incomplete bundles before migration decisions | Specification adequacy or semantic correctness |
| Are report rows internally consistent with the frozen plan and artifacts? | Cross-artifact cohort coverage, candidate manifest/refusals exact accounting, measurement manifest/report binding | Internal consistency across plan, reports, candidates, refusals, and measurement completion declarations | That the original measurement actually ran as declared |
| Do verdict rows agree mechanically with persisted artifact bytes? | Frozen decision-table reapplication, row evidence digest binding, retention/vacuity artifact cross-checks | Artifact-byte verdict agreement: rows are the mechanical result of applying frozen rules to the pinned artifact contents | Correctness of those rules, correctness of the verifier, live defect detection, or semantic equivalence |
| Can outcomes be compared across rounds without silent denominator changes? | Frozen cohort keys, adopted/refused exact coverage, denominator exclusion of `generation_refused`, round-specific compatibility revision | Stable accounting of adopted versus refused rows and round-to-round structural comparability | Statistical significance, adequacy, or approval |
| Can a migration gate reject tampered or superseded evidence? | Consumer fail-closed results, supersession records, amended-bundle re-verification overlays | Evidence-chain integrity and explicit amendment history | Proof that no other undetected tampering occurred |
| Can the evidence be cited as a migration readiness input? | Consumer-verified round-1/round-2 bundle summaries with trust-boundary text | A bounded integrity input in a broader migration review | A standalone migration approval decision |
| Can exact producer measurement replay be claimed? | Only a future exact-binary replay lane with complete input closure | Replay agreement under a declared environment | Currently not established for round-1/round-2; binary, port-source, witness-input, and runtime closure gaps must be resolved |

## Evidence classes in practical terms

### Internal consistency

Use this when the migration decision depends on whether the evidence package is coherent: every report row is accounted for, refs resolve, candidate/refusal coverage is exact, and manifest completion declarations agree with report presence. This is adoption-critical because inconsistent evidence should not even enter semantic review.

Do not use it as evidence that the migration outcome is correct.

### Digest integrity

Use this when the question is byte identity: whether the artifact being reviewed is the artifact that was frozen, packaged, and independently re-checked. Digest integrity is strong against accidental or post-packaging byte drift when the consumer independently recomputes it.

Do not use it as provenance of the original execution environment, actor identity, or build correctness. A digest binds bytes; it does not explain how those bytes came into existence.

### Schema exactness

Use this as a gate for machine interpretability. Exact-key schemas and strict parsing prevent unknown categories, fabricated aggregate fields, duplicate keys, non-finite values, and silent format drift from entering the decision process.

Do not use schema conformance as semantic adequacy. A perfectly schema-valid artifact can still be semantically wrong, incomplete, or irrelevant.

### Artifact-byte verdict agreement

Use this when deciding whether report rows are faithful mechanical transcriptions of pinned artifact bytes under the frozen decision table. This is the strongest outcome-related evidence currently supplied by the byte-level consumer lanes.

Do not use it as evidence that the verifier's verdict is semantically correct, that the candidate implementation is correct, that a defect was actually detected in live code, or that implementations are equivalent.

## Round-specific adoption notes

### Round-1

Round-1 is useful as a first-pass conforming example: both lanes verified without a detected packaging/provenance defect. It can be cited as stable consumer-verified evidence within the byte/binding boundary. Because it did not exercise a real consumer rejection, it provides less evidence about the detection strength of the consumer process itself.

### Round-2

Round-2 is useful both as final consumer-verified evidence and as evidence that fail-closed checking works in practice. The first bundle was rejected for producer-reference and witness-provenance defects; the amended bundle verified. Migration users should cite the amended bundle and preserve the supersession context rather than treating the clean final result as if the first failure never existed.

Round-2 also introduces refusal-aware accounting. Adopted rows and `generation_refused` rows are exactly accounted, but refused rows are excluded from measurement denominators. Migration reports must not silently count refused rows as measured outcomes.

## Non-negotiable exclusions

No round-1/round-2 consumer-verified evidence should be cited as establishing:

- semantic correctness of candidate implementations;
- approval or readiness by itself;
- resolution, separation, detection, or semantic equivalence;
- live defect detection in original-language implementations;
- adequacy of specifications or benchmarks;
- actor identity or timestamp truth;
- access-log completeness or honest access-phase declarations;
- actual uniform-blind generation behavior;
- executor build authenticity or correctness;
- exact measurement replay before a complete replay-input closure exists.

Those require separate evidence lanes. In particular, semantic migration approval remains a human/process decision informed by evidence, not a property emitted by consumer verification.

## Recommended adoption pattern

1. Treat byte-level consumer verification as a mandatory integrity gate.
2. Attach the trust-boundary text wherever round-1/round-2 evidence is cited.
3. Separate integrity status from semantic review status in migration dashboards and checklists.
4. Preserve superseded/failed evidence states; do not overwrite them with final clean results.
5. Require exact-replay or certificate-validation evidence before making stronger claims about measurement execution.
6. Escalate any schema, digest, coverage, or verdict-agreement failure as evidence-chain failure, not as a semantic bug in the migration candidate.
