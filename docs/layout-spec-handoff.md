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
