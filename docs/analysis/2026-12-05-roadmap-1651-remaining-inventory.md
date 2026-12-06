# mumei#1651 roadmap remaining-work inventory

Date: 2026-12-05
Status: cross-repo alignment review for prioritization/tagging input

## Scope, cutoff, and boundary

Subject: [mumei-lang/mumei#1651 — post-v0.7.3 次期横断ロードマップ案](https://github.com/mumei-lang/mumei/issues/1651), currently open.

Evidence cutoff: artifacts and issue comments visible on 2026-12-05 through iteration-2 round-4/T7 consumer work. Round-5 measurement/report outcomes are deliberately excluded because this session remains under the round-5 generation blind boundary. No round-5 artifact was read for this inventory.

This is a roadmap bookkeeping analysis only. It never claims correctness, adequacy, approval, live defect detection, resolution truth, separation, semantic equivalence, productivity, or business approval.

## Executive inventory

Broadly complete or substantially advanced:

- post-Wave-4 evidence baseline bookkeeping and canonical numeric interpretation;
- audit evidence tiering separation for verified defect evidence vs LLM hypothesis/spec diagnostics;
- payment-ledger golden path evidence-pack scaffolding, including readiness packaging, mutation sensitivity evidence, decision-chain artifacts, and consumer re-check lanes;
- iteration-2 measurement/evidence-chain machinery through round-4, including refusal-aware accounting, sidecar closure, compatibility profiles, consumer replay stages, and exact replay normalization repair;
- Lean kernel axiom-audit surfacing is present in verifier/certificate surfaces.

Still materially incomplete full-size work:

1. **weekly lane first observation and operations follow-through** — observation was scheduled but not yet due/observed at this cutoff;
2. **golden-path productization beyond the current payment-ledger scaffold** — one-command consumer verification exists in pieces, but a fresh adopter path and public critical-function evidence pack are not yet v0.7.4-release-grade;
3. **generalized Verified Specification Engineering loop** — traceability/schema and payment-specific validation exist, but generalized discovery/validation/refinement productization and quantitative exit measurements are incomplete;
4. **adoption noise reduction across real OSS migrations** — EAFP/Mapping/count/maxsplit/TYPE_CHECKING limitations are not comprehensively modeled;
5. **semantic evidence-chain completion** — taxonomy exists, but execution log ↔ certificate ↔ native bundle ↔ audit evidence joins and uniform acceptance vocabulary remain incomplete;
6. **Machine-TV independent ISA semantics pilot** — required before any array-memory go/no-go;
7. **Lean structural lemma lane for naturally occurring unknowns** — design/implementation and quantitative non-applicability evidence remain open;
8. **v0.7.4 release readiness** — mostly future work (renamed from v1.0 productization per user versioning policy 2026-12-06: v0.7.4 next tag, no v1.0);
9. **roadmap single-source-of-truth closeout** — #1651 remains open and needs explicit status reconciliation/tagging.

Deferred by explicit decision, not forgotten defects:

- sigsum live submission until DNS/token operations exist;
- array memory modeling until independent ISA memory/addressing prerequisites are sufficient;
- cvc5/Carcara adapter implementation;
- coverage expansion without independent semantics;
- WASM/no_std/verified assembly/capability authority integration.

## Phase 0 — closeout and operational holes

| item | status at cutoff | evidence / remaining action |
|---|---|---|
| update #1514 or create successor roadmap | **partial** | #1651 exists as successor candidate but remains open; single-source-of-truth closeout not finished |
| close Machine-TV Wave 4 and reclassify remainder as assurance depth | **substantially complete** | canonical baseline in [mumei#1657](https://github.com/mumei-lang/mumei/pull/1657), `docs/analysis/2026-12-03-post-v073-evidence-baseline.md`; remaining assurance-depth work still open |
| observe weekly lane first run (Lean E2E, sigsum monitor) | **not complete** | first observation was scheduled for 2026-12-07 10:23 UTC; no observed result at cutoff |
| CI lane registration checker | **substantially complete in mumei-agent** | `scripts/check_test_lane_registration.py` and lane-registration enforcement exist; cross-repo uniform adoption should be confirmed before roadmap close |
| Homebrew tap token rotation | **complete as documented operational limitation** | rotation itself is operator-only secret management; documented in [mumei#1659](https://github.com/mumei-lang/mumei/pull/1659) |
| reconcile mixed numeric baselines in README/BENCHMARKS/ADOPTION_EVIDENCE/roadmap | **substantially complete** | canonical interpretation documented in #1657; future edits must preserve the canonical baseline |
| Wave 4 close documented | **complete** | same baseline |
| weekly lane observed at least once | **not complete** | pending scheduled observation |
| next roadmap becomes single source of truth | **not complete** | this inventory is an input, not closeout |
| old numbers not misread as current | **partial** | canonical doc exists, but ongoing editorial discipline remains |

## Phase 1 — real end-to-end golden path

| implementation slice | status at cutoff | evidence / remaining action |
|---|---|---|
| select one critical function from real/near-real consumer fixture | **complete for payment-ledger scaffold** | payment-ledger lane exists in consumer evidence |
| audit finding / migration readiness / host type fidelity human-reviewable | **substantially complete** | migration readiness/trust report surfaces exist; host-type semantic correspondence remains explicitly bounded |
| discover requirements and expose atomic requirements | **partial** | digest-bound intent-traceability artifact and payment requirement matrices exist; generalized discovery loop remains open |
| create non-vacuous contract and inspect contradiction/vacuity/reachability/missing assumptions | **partial/substantially complete for payment scaffold** | payment lane has non-vacuous narrowed contract and spec validation artifacts; generalized product loop incomplete |
| attach mutation/vacuity/counterexample/requirement trace | **substantially complete for payment scaffold** | mutation sensitivity matrix exists; two accepted insensitive controls remain visible and require reviewer attention |
| classify counterexample/unknown as implementation/spec/missing-assumption/solver limitation | **partial** | audit tiering and refinement artifacts exist, but uniform cross-lane failure taxonomy is not complete |
| verify → proof certificate → native bundle / machine-TV or outside-profile | **partial** | chain components exist; execution-log chaining in consumer CI was blocked by an older pinned release lacking the feature |
| consumer downloads/re-checks artifact | **substantially complete for selected lanes** | consumer-pilot re-check lanes exist; not yet a polished fresh-adopter one-command path |
| report separates verified/refuted/unverifiable/assumed/not_established/spec_refinement | **partial** | migration trust/report and audit tiers separate several classes; exact target vocabulary not yet uniform everywhere |

Phase-1 exit criteria:

| exit criterion | status |
|---|---|
| at least one real migration candidate `ready_for_human_review` | **met narrowly as packaging vocabulary** — payment readiness report contains `ready_for_human_review`; this is never approval/correctness/adequacy |
| non-vacuous contract kills at least one meaningful mutation | **partially met with honest caveat** — mutation matrix exists, but 2 controls are recorded insensitive/accepted and require attention |
| host type/semantic correspondence gaps visible as blocker/assumption | **substantially met as explicit-boundary evidence** |
| consumer can re-check evidence pack in one command | **partial** — validators exist, but UX is not yet fresh-consumer productization |
| weak skeleton never appears ready | **machinery present** — fail-closed/tiered surfaces exist; continuous regression coverage required |

## Phase 2 — Verified Specification Engineering

| implementation slice | status at cutoff | remaining full-size work |
|---|---|---|
| Specification Discovery from natural language/code/docs/business rules | **partial** | generalized extraction/atomic decomposition beyond current lanes |
| provenance/confidence/human-approval state on atomic requirements | **partial** | schema exists; complete adoption and validation across golden path incomplete |
| unformalized requirements explicit rather than omitted | **substantially complete in payment lane** | generalize and enforce across lanes |
| requirement → clause `intent_fidelity` evidence | **partial** | initial digest-bound linkage exists; richer clause-level fidelity/evidence model remains open |
| consistency/completeness/non-vacuity/reachability/traceability reported separately | **partial** | payment artifacts cover parts; unified report and completeness/reachability semantics incomplete |
| adequacy evidence as external basis/human approval/unapproved state | **partial** | decision packets/records exist; no adequacy claim machinery should ever auto-approve |
| failure classification implementation/spec/missing-assumption/solver limitation | **partial** | audit tiering exists, but iteration-wide uniform classification remains incomplete |
| LLM-written contract mutation-control immediate evaluation / missing-clause suggestions | **partial** | mutation-control machinery exists; generator-integrated immediate loop remains open |
| generator uses strengthening lessons | **partial** | iteration-2 rounds informed guidance, but quantitative target not demonstrated |
| versioned spec refinement evidence with diff/reason/basis/impact/approval | **partial/substantially advanced** | payment/ymd2ord artifacts exist; general schema enforcement across all refinement paths remains open |
| audit evidence tiering | **substantially complete** | mumei-agent tier vocabulary separates verified defect evidence, LLM hypotheses, spec quality, unsupported extraction, environment, refinement candidates; CI fail policy is tier-aware |
| spec diagnostics never mixed into findings | **substantially complete** | same tiering work |
| LLM hypotheses excluded from default CI failure | **complete in current design** | tier-aware default is implemented in mumei-agent |
| adoption noise reduction for EAFP/Mapping/count/maxsplit/TYPE_CHECKING rows | **not complete** | remains a full-size task |

Quantitative exits:

| metric | status |
|---|---|
| `mumei + LLM contract` false acceptance ≤1/71 | **not established** — no current comparable measurement at cutoff |
| both-right drop within -2 | **not established** |
| no-LLM fixed false alarm remains 0 | **requires fresh benchmark confirmation** |
| no-LLM detected 50/171 at precision ≥90% | **not established** |
| verified lane 0 fixed false alarms / hypothesis lane separated | **machinery complete, quantitative fresh measurement pending** |
| golden-path atomic requirements 100% classified | **not established** |
| spec changes 100% diff/reason/basis/approval; unapproved weakening unused | **partial; not established at 100% across all lanes** |
| real OSS migration candidate ready ≥1 | **narrowly met for payment packaging, not broad real-OSS adoption** |

## Phase 3 — Evidence Chain semantic completeness

| item | status at cutoff | remaining full-size work |
|---|---|---|
| evidence edge taxonomy | **substantially complete as taxonomy** | content identity / semantic equality / translation validation / finite observation / producer-declared / assumed correspondence / unsupported distinctions appear in docs/reports |
| execution log ↔ certificate ↔ native bundle ↔ audit evidence join | **partial** | execution-log chaining was blocked in consumer CI by an older pinned release; release/update plus end-to-end join remains open |
| consumer report distinguishes recomputed/producer-declared/not-established | **substantially complete in consumer-pilot lanes** | reports enumerate boundaries; unify across release/demo/evidence-pack surfaces |
| RFC3161/sigsum positioned as timestamp authenticity only | **complete as documented boundary** | live sigsum remains deferred by prerequisite |
| same acceptance vocabulary across release artifact / consumer pilot / demo pack | **partial** | vocabulary alignment remains open |

Phase-3 exits:

| exit | status |
|---|---|
| one-command consumer verification emits trust report, not just pass/fail | **partial** — migration trust report exists, not yet universal one-command product |
| `links_not_established` machine-readable | **partial** — not-established classes are represented, but exact field/contract not universal |
| assumed correspondence never accepted without consumer opt-in | **design present; universal enforcement unverified** |
| cryptographic and semantic chains not conflated | **substantially complete in docs/reports** |

## Phase 4 — Machine-TV / Lean assurance depth

| item | status at cutoff | remaining full-size work |
|---|---|---|
| independent ISA semantics pilot for admitted integer ALU/flags/width conversion/shift/SIB memory forms | **not complete** | primary prerequisite before array-memory decision |
| SIB/addressing negative controls + independent semantics before memory-shaped domain | **not complete** | required trust prerequisite |
| array parameter memory go/no-go after prerequisites | **deferred correctly** | do not start before independent semantics evidence |
| bounded/explicit-unsupported treatment of `sum` | **complete as boundary decision** | implementation admission remains unsupported unless independently justified |
| Lean bv64 scalar stable slice | **substantially complete** | bv64 scalar bridge/dual check exists; avoid expanding surface blindly |
| consumer-visible `Lean.ofReduceBool` allowance/axiom audit | **partial/substantially complete in verifier surfaces** | kernel axiom-audit metadata and rejection surfaces exist; consumer-side uniform report join remains open |
| structural lemma lane for real Z3 unknowns | **not complete** | full-size design/implementation task |
| array/quantifier/recursion support | **deferred correctly** | wait for naturally occurring demand |

## Phase 5 — v0.7.4 release readiness

| exit candidate | status |
|---|---|
| fresh consumer repo can introduce audit CI within 10 minutes | **not established** |
| deterministic verified lane and LLM hypothesis lane separated in UX | **partial/substantially complete in machinery; product UX not finished** |
| one real critical function evidence pack public | **partial** — internal consumer evidence exists, public polished pack not established |
| release artifact consumer-verifiable | **partial/substantially advanced** — v0.7.3 artifact consumer re-check exists, but execution-chain join/release currency remains open |
| trust report separates proof/finite observation/assumption/unsupported | **partial** |
| threat model and evidence acceptance policy fixed as v0.7.4 contract | **not complete** |

## User decision points already resolved or still open

| decision point | current reading |
|---|---|
| v0.8 main outcome | **resolved** — real migration golden path |
| first vertical | **resolved** — payment/consumer-like backend business logic |
| audit default mode | **resolved** — deterministic strict lane default, LLM hypotheses separated |
| array memory modeling | **deferred pending prerequisites** |
| sigsum live | **deferred pending DNS/token operations** |

## Recommended remaining full-size task inventory

Priority order for roadmap tagging:

1. **Roadmap closeout/update**: reconcile this inventory into #1651 or successor, explicitly marking deferred vs completed vs open.
2. **Weekly operations evidence**: observe and record first weekly lane result; define owner/action if it fails.
3. **Golden-path hardening**: close payment-ledger reviewer-visible insensitive mutation controls or record explicit accepted risk; make one-command consumer verification reproducible by a fresh consumer.
4. **Spec-engineering generalization**: extract the payment-specific requirement/trace/refinement machinery into reusable schemas and workflows; measure the quantitative exits.
5. **Adoption noise modeling**: handle EAFP/Mapping/count/maxsplit/TYPE_CHECKING-only rows explicitly in migration readiness.
6. **Semantic evidence join**: finish execution log ↔ certificate ↔ native bundle ↔ audit evidence linkage after releasing/pinning a mumei version containing execution-log support.
7. **Acceptance vocabulary unification**: one versioned vocabulary across release, consumer pilot, and demo packs, including machine-readable `links_not_established` and opt-in assumptions.
8. **Machine-TV independent ISA semantics pilot**: complete admitted-forms semantics before any array-memory go/no-go.
9. **Lean structural lemma lane**: target naturally observed unknowns only; quantify non-applicability if no suitable obligations exist.
10. **v0.7.4 release-readiness contract**: threat model, evidence acceptance policy, fresh-consumer installation UX, and public critical-function evidence pack.

## Non-goals to keep explicitly deferred

Do not re-open these merely because they are unfinished: WASM/no_std/verified assembly/capability integration, cvc5/Carcara adapters, machine-TV coverage expansion without independent semantics, regex/string patching of proof artifacts, mixing LLM-only findings into verified findings, recall-only benchmark optimization, weak `true/true` migration readiness, or unapproved spec weakening as acceptance improvement.
