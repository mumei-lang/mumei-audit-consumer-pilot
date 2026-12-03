# Independent consumer re-check of the `_ymd2ord` evidence pack

`scripts/recheck_ymd2ord_pack.py` re-checks the pinned `mumei-demo`
migration evidence pack for `dateutil.tz._tzfile._CalendarOffset._ymd2ord`
with consumer-owned validation logic. It never invokes a producer script.

## What is independent, what is trusted

**Independent consumer recomputation** (no trust in producer software):

- artifact sha256 digests, recomputed byte-for-byte;
- ordinal arithmetic: two implementations written/owned here — direct
  proleptic Gregorian arithmetic in the harness and the Python standard
  library `datetime` — cross-checked against each other at boundary cases
  (epoch, pre-epoch, leap, century, 400-year, rollover) in the test suite;
- structural consistency of the requirement matrix, domain decisions and
  mutation matrix (vocabulary, expectation/sensitivity agreement, pre-image
  anchoring, exactly-one fidelity-gap row);
- vacuity inspection of the weak `true/true` provenance artifact.

**Trusted only when explicitly supplied**: `mumei verify` and the mutation
control rerun execute the `--mumei-bin` binary. That binary is a trusted
input — a compromised binary could report anything. When no binary is
supplied both checks are `not_established`: never a failure, never silent
success.

**Never established by this harness**: host semantic equivalence,
business/domain adequacy, assumed constructor correspondence, invalid-date
host behavior, the pre-1970 contract domain. Pre-1970 observation rows are
reported as finite observations outside the reviewed contract even when
extended arithmetic happens to agree with them.

## Running

```bash
python3 scripts/recheck_ymd2ord_pack.py --pack-dir evidence/ymd2ord-pack --json
python3 scripts/recheck_ymd2ord_pack.py --pack-dir evidence/ymd2ord-pack --mumei-bin /path/to/mumei --json
python3 -m pytest tests/test_recheck_ymd2ord_pack.py -q
```

`scripts/fetch_ymd2ord_pack.py` is the thin optional acquisition step that
re-downloads the pinned bytes from the recorded producer revision. It is
outside the verifier core; the digest pins are the integrity boundary for
whatever it fetches.

## Provenance

`evidence/ymd2ord-pack/PINNED_SOURCE.json` records the producer revision
(`mumei-lang/mumei-demo` commit `3b36006` — see PINNED_SOURCE.json for the full revision).
The basename mapping from producer repo-relative paths is a consumer-side
decision documented in the harness.

## Additive agent specification-quality evidence

Following mumei-demo#486 the vendored pack (producer revision `042f926`) includes the pinned `agent_spec_quality_ymd2ord.py` producer script with role `additive_evidence_producer` and `adoption_evidence: false`. The re-check validates the boundary structurally — never by executing the script:

- approval-laundering control: a pack entry marking generated evidence as adoption evidence is a hard failure
- pinned-script boundary markers: schema constant, `deterministic-generation` provenance, explicit `not_established` handling must be present in the vendored bytes
- vendored generated artifacts (when present) are strictly validated: correct schema, documented status vocabulary, trust-boundary text verbatim; malformed, overclaiming or boundary-weakened content fails closed
- absent generated artifacts are explicit `not_established` — never failure, never success

This evidence is contract-strength evidence only. It is not host semantic equivalence, not business adequacy, not human approval — and it does not close the valid-month host/adequacy gap, which no specification-quality evidence can close by nature.

## Reviewer-curated traceability boundary (post-mumei-demo#492)

The refreshed pack (producer revision `c150322`) vendors `agent_traceability.json` — a reviewer-curated `mumei-agent.requirement-traceability/v1` fixture converted from the demo-local requirement rows. The `agent_traceability_boundary` re-check validates, structurally and never by execution:

- provenance is explicitly `reviewer-curated`; mined, LLM-only or unmarked provenance fails closed
- every clause link targets an atom present in the vendored `ymd2ord.mm` — a typo'd link is an integrity failure
- requirement ids cross-check against the demo-local rows — a dropped requirement is a silent pass and therefore a failure
- approval states stay inside vocabulary and `approved`/`rejected` rows must name an actor

Honest gap rows (`unformalized`, `needs_review`) are evidence, not failures: the check establishes on the real pack precisely because it carries them. Fidelity `needs_review` caused by unformalized requirements is neither failure nor approval — it is the honest state of the evidence. The fixture evidences requirement-intent linkage only: never host semantic equivalence, business adequacy, the valid-month gap, or human approval of the migration.


## Epoch-ordinal refinement boundary (post-mumei-demo#497)

The refreshed pack (producer revision `3b36006`) also vendors the specification-refinement chain for the `719162` → `719163` correction: a retrospective pre-correction traceability artifact, the current curated traceability artifact, and a `mumei-agent.spec-refinement-review/v1` review artifact. The `epoch_refinement_boundary` re-check validates exact requirement coverage, before/after linkage snapshots, the single modified REQ-R4 entry, epoch constants, rationale and approval semantics, evidence-reference shape, and the boundary text.

The before artifact is valid only when explicitly marked `reviewer-curated-retrospective-reconstruction`; hiding that provenance or recasting it as historical curated evidence fails closed. Refinement entries must remain honestly unreviewed unless a human decision is explicitly recorded with an actor. Artifact creation is never approval.

This check establishes structural refinement-chain integrity only. It does not approve the correction, prove host semantic equivalence, establish business-domain adequacy, or close the valid-month fidelity gap.


## Producer edge-classification metadata cross-check (post-mumei-demo#503)

The refreshed pack (producer revision `29e4ad7`) carries additive `producer_classification` fields on every artifact. The `producer_metadata` re-check cross-checks them as **producer_declared input only** — semantic drift detection, never independent evidence:

- agreement passes; a strictly weaker claim passes with an `agree_conservative` note; a strictly stronger claim is `producer_overclaim` and fails
- vocabulary outside the consumer-pinned taxonomy, terminal absence classes (`unsupported`/`not_established`) as positive claims, and malformed metadata all fail closed
- absent metadata passes as `not_established` — pre-metadata packs remain backward compatible
- **taxonomy-version pinning**: the consumer pins the taxonomy version it implements as a content digest over its pinned vocabulary (`consumer-taxonomy-sha256:<digest>`), so a taxonomy change is visible in the pin itself. If producer metadata ever declares a mismatching taxonomy version, the cross-check degrades to structural-only checking (the pre-metadata baseline) with an explicit note — never failing previously passable evidence. Unversioned producer metadata is cross-checked under the consumer-pinned taxonomy with a note, since additive-optional emission predates versioning

The consumer's expectations are derived consumer-side from artifact roles — pinned bytes expect `content_identity`; only the mutation matrix expects `finite_observation` because its rows are genuinely rerun through real verification. Nothing in this lane ever upgrades a producer claim into independent evidence or semantic equality, and no consumer edge class changes because of metadata content.
