# Execution log / certificate / audit evidence join design

Date: 2026-12-05
Status: schema design plus feasibility review of current consumer-pilot artifacts

## Boundary

This design concerns evidence linkage only. It never claims correctness, adequacy, approval, live defect detection, resolution, separation, semantic equivalence, build provenance, or execution correctness. Round-5 outcomes are excluded.

## Goal

Define a consumer-side join artifact that makes explicit which evidence edges are independently recomputed, producer-declared, finite observations, assumed correspondences, unsupported, or not established across:

1. execution logs;
2. proof certificates;
3. native bundles / machine-native evidence;
4. audit findings and migration execution artifacts.

## Existing artifact shapes observed

Current consumer-pilot artifacts expose these mechanically visible anchors:

| artifact | existing anchors | limitation |
|---|---|---|
| `proof-cert.json` | `file`, atom rows, `certificate_hash`, mumei/z3 versions | no execution-log join key |
| `native-bundle.json` | schema `mumei.native-module-bundle/v2`, `source`, build objects, file entries | certificate/audit linkage is not explicit as a versioned edge |
| T7 `audit.json` | source dir, file results, violations/diagnostics/finding counts | no schema field, no digest-pinned execution/certificate links |
| T7 `migration_execution.json` | schema `mumei.migration-execution/v1`, artifact paths, candidates, audit object, evidence boundary | references artifact paths but does not provide a universal join graph |

## Proposed schema: `mumei-audit-consumer-pilot.evidence-join/v0`

Top-level exact keys:

```json
{
  "schema": "mumei-audit-consumer-pilot.evidence-join/v0",
  "join_id": "string",
  "created_at": "RFC3339 string",
  "subjects": [],
  "artifacts": [],
  "edges": [],
  "unresolved": [],
  "boundary": "evidence linkage only"
}
```

### subjects

Each subject identifies the thing evidence is about:

- `source_file`: digest-pinned source bytes;
- `atom`: source file plus atom name and byte span when available;
- `migration_candidate`: stable candidate id plus source/target identities;
- `native_object`: digest-pinned object bytes;
- `audit_finding`: stable finding fingerprint plus artifact digest.

### artifacts

Each artifact entry carries:

- `artifact_id` local to the join;
- `kind`: `execution_log`, `proof_certificate`, `native_bundle`, `audit`, `migration_execution`, `other`;
- `path` or external reference class;
- `sha256` and `byte_count` when bytes are consumer-held;
- `producer` / `consumer` origin label;
- `schema` when present;
- `captured_at`.

Digest absence is allowed only with explicit `digest_status: not_available`; it cannot silently pass validation.

### edges

Each edge carries:

- `from_artifact` / `to_artifact` or `subject`;
- `edge_kind`:
  - `content_identity`
  - `independent_recomputation`
  - `proof_certificate_binding`
  - `finite_execution_observation`
  - `producer_declared_correspondence`
  - `assumed_correspondence`
  - `audit_finding_reference`
  - `migration_candidate_reference`
  - `unsupported`
  - `not_established`
- `taxonomy`: `content_identity`, `semantic_equality`, `translation_validation`, `finite_observation`, `producer_declared`, `assumed_correspondence`, `unsupported`;
- `establishment`: `established`, `not_established`, `producer_declared`, `assumed`, `unsupported`;
- `evidence` list of digest-pinned artifact references;
- `notes` bounded free text.

An `assumed_correspondence` edge must carry `consumer_opt_in: true`; otherwise validation fails closed. `semantic_equality` and `translation_validation` are not established by the current consumer join corpus and fail closed in this v0 machinery unless a separate explicit evidence lane is introduced.

### unresolved

Machine-readable unresolved entries must include:

- `subject` or artifact pair;
- `reason`;
- `required_evidence`;
- `blocking`: boolean.

This is the intended machine-readable `links_not_established` surface.

## Feasibility against existing artifacts

### Feasible now

1. Digest-bind `proof-cert.json`, `native-bundle.json`, T7 `audit.json`, and `migration_execution.json` as artifacts.
2. Create explicit artifact-level edges from migration execution to audit artifact using existing `artifact_paths`/embedded audit reference.
3. Create proof-certificate ↔ native-bundle content/correspondence edges when source/file identities can be digest-pinned.
4. Represent missing execution-log edges as `not_established` rather than omission.
5. Validate exact keys, digest closure, controlled edge vocabulary, and opt-in assumptions.

### Not established now

1. A complete execution log ↔ certificate ↔ native bundle ↔ audit join. `docs/EXECUTION_CHAIN_ADOPTION.md` records that the pilot's older pinned release predates upstream execution-log support, so end-to-end chain evidence was blocked at that pin.
2. Stable audit-finding-to-certificate atom joins. Current audit artifacts do not expose a uniform certificate atom key.
3. Semantic correspondence. Even a digest-complete join cannot prove source/native semantic equivalence.
4. Fresh one-command consumer UX. This design is schema/feasibility only.

## Validator requirements

A future `validate_evidence_join.py` should fail closed on:

- duplicate JSON keys or exact-schema violations;
- artifact digest/byte-count mismatch for consumer-held bytes;
- unknown artifact or edge kinds;
- edge references to missing artifacts/subjects;
- `assumed_correspondence` without explicit consumer opt-in;
- absent `links_not_established` entries when a required chain edge is missing;
- upgrade of finite observations or producer declarations into semantic equality;
- post hoc rewriting rather than supersession.

## Incremental implementation plan

1. Implement schema validator and synthetic fixtures.
2. Build a join artifact for the existing native-object acceptance evidence.
3. Build a join artifact for T7 migration execution/audit artifacts.
4. Add machine-readable `links_not_established` for missing execution-log support.
5. After a mumei release containing execution-log support is pinned, capture real execution-log bytes and complete the chain without rewriting the historical not-established record.

## Conclusion

A useful consumer-side join schema is feasible with existing artifacts, but the full chain remains not established at the current pinned release. The correct first implementation is therefore a fail-closed join validator plus explicit missing-edge reporting, not a claim that the chain already exists.
