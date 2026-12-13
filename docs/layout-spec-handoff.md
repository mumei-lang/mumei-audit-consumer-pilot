# Producer layout-spec handoff

Run `python3 scripts/validate_layout_spec_handoff.py .` from the consumer
checkout. The offline validator reads the commit-scoped bundle under
`evidence/schema-registry/layout-spec-handoff/` and the independent
`profiles/layout-spec-compatibility/v0.json`.

## Source and inventory

The bundle is from
[mumei-demo at 7a01e9bd](https://github.com/mumei-lang/mumei-demo/commit/7a01e9bdc21de1e32e8e4290b3ad893ef687253d).
The registry, manifest, and each distinct pinned Markdown file were copied
by locating their exact paths with `git ls-tree` and reading their regular-file
blob objects with `git cat-file blob`, not by copying a working tree. The
consumer-owned `PINNED_SOURCE.json` records the producer repository and full
commit, and the relative path, SHA-256 and byte count of each file.

The validator checks the whole bundle for symlinks and non-regular files,
requires the exact pinned tree, and checks the pin, registry, manifest and
spec bytes against one another. Registry IDs must appear exactly once in
the manifest in lexical order. Shared specs are vendored once. An all-null
layout row records membership only; it cannot establish compatibility.

## Consumer binding and exit codes

The profile binds the semantic-copy measurement layout, OpenRouter preflight,
and the Lane C cache policy and v1 provenance layout. Each profile digest and
the vendored registry path and digest must agree with the consumer's
independently held reference. The semantic-copy assessor keeps its original
reference revision; the newer bundle supplies the same spec bytes.
The profile records the reviewed fields and unchecked behavior for the
preflight and Lane C validators. These are scope notes, not checks executed
by the handoff validator. The handoff verifies the layout binding, not a
fresh run of the named validators.

| Outcome | Meaning | Exit |
| --- | --- | --- |
| `verified` | The complete inventory and all named digest bindings agree. | 0 |
| `not_established` | An input is absent, unsafe, malformed, inconsistent, or the requested binding cannot be established. | 1 |
| `inconclusive` | The inventory passes, but the profile requests no compatibility binding. | 1 |

Offline validation trusts the reviewed consumer pin and does not prove the
producer commit or authenticate a coherently replaced bundle and pin. A
refresh must repeat the Git-object import and review the independent binding.
The files are read from a controlled checkout; concurrent replacement races
are out of scope. No verdict asserts correctness, adequacy, semantic
equivalence, human approval, or production acceptance.

## Re-pin after a producer manifest update

1. Fetch `mumei-demo` main and choose the full SHA of the merged producer
   commit. In a clean producer checkout at that SHA, run
   `python3 scripts/build_schema_registry.py --check` and
   `python3 scripts/build_layout_spec_manifest.py --check`. Stop if either
   reports drift; do not repair producer bytes in the consumer.
2. Create a fresh `evidence/schema-registry/layout-spec-handoff/<full-sha>/`
   directory. Import `schemas/registry.json`, `schemas/layout-spec-manifest.json`,
   and each distinct non-null `layout_spec` path in that manifest. Use
   `git ls-tree -r --full-tree <full-sha> -- <path>` in the producer repository:
   require exactly one entry with that exact path, type `blob`, and mode
   `100644` or `100755`. Write the bytes from `git cat-file blob <object-id>`
   to the same relative path under the new bundle. Do not copy checked-out
   files, normalize line endings, or import a file for an all-null row.
3. Generate `PINNED_SOURCE.json` with exactly these top-level keys:
   `schema` (`mumei-audit-consumer-pilot.layout-spec-handoff-pin/v0`),
   `producer_repository` (`mumei-lang/mumei-demo`), `producer_commit` (the full
   SHA), and `files`. For every imported file, record `path` (bundle-relative),
   `sha256` (SHA-256 of the raw bytes, lowercase hex), and `bytes` (raw length).
   Sort rows by path, exclude `PINNED_SOURCE.json` itself, and write UTF-8 JSON
   with a final newline. Compare each staged file's bytes with the producer
   blob before committing.
4. Update `COMMIT` in `scripts/validate_layout_spec_handoff.py`, the source link
   above, and the committed-bundle assertions in the handoff and crosscheck
   tests. Review each bound schema against its named validator. If a bound spec
   changed or is no longer pinned, stop for compatibility review; do not copy
   the new producer digest into the independent reference or drop the binding
   just to make the check pass. Remove the old commit-scoped bundle once no
   references to it remain.
5. In `profiles/schema-registry-crosscheck/v0.json`, update `producer_commit`,
   `vendored_registry`, and the registry byte count and SHA-256. Recompute the
   crosscheck profile's byte count and SHA-256 in
   `profiles/v074-readiness-inventory-drift/v0.json` and
   `metrics/v074-tag-decision-evidence-index/v0.json`. Review the transition
   reported by the tracking validator; leave its historical baseline and
   release decisions unchanged. If the JSON inventory changes, recompute
   `metrics/acceptance-vocabulary-audit/v0.json` using
   `scripts/validate_acceptance_vocabulary_audit.py::scan`; review any change
   beyond the expected file-count difference.
6. From the consumer root, run the handoff CLI above and the affected CI tests:

   ```sh
   python3 -m pytest -q tests/test_layout_spec_handoff.py \
     tests/test_schema_registry_crosscheck.py tests/test_schema_registry_crosscheck_tracking.py \
     tests/test_v074_release_readiness_inventory_drift.py tests/test_v074_tag_decision_evidence_index.py \
     tests/test_acceptance_vocabulary_audit.py
   ```

   Confirm the CLI reports `verified` for the new commit with the expected
   inventory and bindings, and review any new registry integration gaps.
