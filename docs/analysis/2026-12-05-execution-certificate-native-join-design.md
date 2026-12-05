# Execution log / certificate / native bundle join design

Date: 2026-12-05
Status: docs-first feasibility design only; implementation prohibited

## Boundary

This document assesses whether consumer-pilot iteration-2 evidence can join to Mumei proof certificates, execution logs, proof bundles, and native-bundle evidence. It does not implement join machinery and does not claim correctness, adequacy, approval, authenticity, semantic equivalence, translation correctness, defect absence, productivity, or outcome quality.

## Existing identity surfaces

| artifact family | available join keys | important limitation |
|---|---|---|
| iteration-2 candidate/manifest/refusal evidence | artifact reference, artifact sha256/byte count, row id, cohort, defect id, run | candidate JSON digest is not necessarily the `.mm` source byte digest |
| iteration-2 replay sidecar | frozen plan digest, producer machinery revision, executor sha256/byte count, z3 runtime sha256/byte count, buggy/fixed `.mm` sha256, witness sha256, row id | sidecar is measurement evidence, not a proof certificate |
| consumer verification results | replay/manifest digests and stage outputs | validates consumer recomputation structure, not producer semantic correctness |
| Mumei execution log | hash-chained verify entries where present | chain presence/content depends on invocation path; it is not automatically linked to iteration row ids |
| Mumei proof certificate schema | `version`, `timestamp`, `z3_version`, `file`, per-atom `name`, `content_hash`, `status`, optional `certificate_hash`, `mumei_version`, `verifier_policy_version`, dependency hashes | no required source-file byte sha256 or executor binary sha256; `content_hash` is opaque to consumers and version-dependent |
| proof bundle | packaged certificate/module entries with translator/provenance metadata | bundle digest authenticates package consistency only when separately pinned; it does not itself authenticate producer intent |
| native-bundle evidence/acceptance | `build_id`, `llvm_sha256`, `object_sha256`, `evidence_fingerprint`, `z3_version`, accepted/outcome fields | iteration-2 rows generally do not build native artifacts, so no natural row-level join exists today |

## Joinability assessment

### Currently strong joins

1. **Iteration row internal joins**: row id plus artifact sha256 already joins candidate rows, vacuity evidence, retention evidence, row evidence, replay inputs, and sidecar ports inside the iteration bundle/sidecar.
2. **Executor/runtime closure inside sidecar**: executor sha256/byte count and pinned z3 runtime sha256/byte count join the exact replay environment.
3. **Native artifact internal joins**: native acceptance evidence can join `llvm_sha256`, `object_sha256`, and `evidence_fingerprint` when those exact bytes and descriptors are retained.

### Weak or absent joins

1. **Iteration candidate → proof certificate**: certificates do not require a source-file byte sha256. A candidate artifact sha256 cannot be assumed to identify the `.mm` source bytes or atom `content_hash`.
2. **Executor binary → certificate**: certificates record `z3_version` and optional compiler metadata, not the digest of the `mumei` executable. The pinned iteration executor sha256 therefore cannot strongly join to a certificate producer.
3. **z3 runtime → certificate**: certificate `z3_version` is a version string, not a digest of the linked runtime bytes. It is weaker than the sidecar z3 sha256.
4. **iteration row → native bundle**: iteration rows do not currently produce native `llvm_sha256`/`object_sha256` artifacts. No row-level join key exists.
5. **execution log → certificate/native evidence**: execution-log entries may prove invocation ordering/content but do not expose a uniform certificate hash or native evidence fingerprint join key across all paths.
6. **frozen plan/policy digest → certificate/native bundle**: no required field in the certificate/native schemas carries these iteration governance digests.

## Proposed join model

Do not infer joins retrospectively. Introduce a versioned additive bridge artifact, tentatively `mumei-audit-consumer-pilot.execution-certificate-native-join/v0`, with exact keys and digest-pinned inputs. Each row-level record should carry only keys that are actually available:

```json
{
  "schema": "mumei-audit-consumer-pilot.execution-certificate-native-join/v0",
  "row_id": "PY05-D01/run1",
  "iteration": {
    "candidate_artifact_sha256": "...",
    "candidate_mm_sha256": "optional exact source bytes",
    "frozen_plan_digest": "...",
    "bundle_sha256": "...",
    "sidecar_sha256": "..."
  },
  "certificate": {
    "certificate_sha256": "...",
    "certificate_hash_field": "optional producer-declared value",
    "atom_content_hashes": {"split_cents": "..."},
    "source_file_sha256": "required if strong source join is claimed",
    "z3_version": "..."
  },
  "native": {
    "build_id": "optional",
    "llvm_sha256": "optional",
    "object_sha256": "optional",
    "evidence_fingerprint": "optional"
  },
  "join_classes": ["row-internal", "certificate-source", "runtime-environment", "native-artifact"],
  "boundary": "join identity evidence only"
}
```

Rules:

- missing optional keys must be explicit absence, not omission ambiguity;
- never derive strong identity from paths, timestamps, version strings, or artifact names alone;
- producer-declared hash fields and consumer-recomputed byte digests must be stored as separate fields;
- if a consumer cannot recompute `content_hash`, treat it as opaque equality-only data;
- a join establishes identity/consistency only, never correctness, authenticity, semantic equivalence, or translation validity.

## Design options

| option | design | trade-off |
|---|---|---|
| A. bridge artifact only | generate an additive join manifest alongside future measurement/native runs | minimal schema disruption; depends on outer artifact retention |
| B. extend proof certificate schema | require source-file sha256, executor digest, runtime digest, and generation/plan provenance in future certificates | strongest direct join but invasive cross-repo schema/version migration |
| C. extend native evidence schema | add iteration row id/frozen plan digest when built in benchmark mode | useful only for benchmark-native integration; not general-purpose |
| D. retrospective inference | infer joins from paths/version strings/content hashes | unsafe; rejected |

Recommended: **A now**, with **B** evaluated as a future schema-versioned improvement. C is appropriate only if a round deliberately includes native-build evidence. D must not be used.

## Feasibility conclusion

Artifact-level join is feasible for iteration-internal evidence and for native-internal evidence. Strong row-level joins from iteration-2 evidence to proof certificates or native bundles are **not established** with current schemas because required byte/provenance keys are absent. A future bridge artifact can establish identity consistency for newly generated evidence, but cannot retroactively repair missing provenance in historical rounds.

## Non-goals

Do not treat hash equality as producer authenticity, semantic correctness, translation correctness, approval, defect absence, or outcome quality. Authenticity requires a separate signature/attestation policy.
