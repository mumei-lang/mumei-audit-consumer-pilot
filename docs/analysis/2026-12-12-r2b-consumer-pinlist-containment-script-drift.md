# R2b consumer-pinlist containment script drift — transparent addendum

This addendum documents deliberate script drift caused by the R2b
CONSUMER_PINLIST read-closure migration. It exists because five historical
analysis reports pin script sha256 digests that no longer match the migrated
scripts. The historical reports are immutable evidence and are **not**
edited; their pins describe the script identities *at their original
publication time* and remain valid as historical identity records. This
addendum follows the same transparency pattern as the R2a addendum
(`2026-12-12-r2a-consumer-pinlist-containment-script-drift.md`).

## What drifted and why

The R2b batch migrated `CONSUMER_PINLIST.sha256` validation in ten
validators onto the merged generic `evidence_containment.consumer_pinlist_verify`
helper (whole-root pregate hard-stop, pinlist read closure, strict lexical
entry validation, duplicate detection, file-set closedness, per-entry read
closure, tar member lexical validation for archive-consuming validators,
cross-tree gating for the fa-correction prompt-strengthening tree). Five of
the migrated scripts are the subjects of digest pins in historical
consumer-recheck reports (the other five migrated scripts —
`validate_encoding_risk_recheck.py`, `validate_exception_join_recheck.py`,
`validate_fa_correction_recheck.py`, `validate_fresh_consumer_recheck.py`,
`validate_fresh_distinctness_recheck.py` — are not pinned in any
docs/analysis report; verified by scanning all docs for their pre-migration
digests):

| script | original pinned sha256 (historical identity) | original bytes | current sha256 after R2b migration | current bytes |
|---|---|---:|---|---:|
| `scripts/validate_error_swallow_recheck.py` | `72359fa948dc497f422a1afdea6fe8004bb872fe57cae9085b362b3d88db7dc2` | 6365 | `26d43f0f7d8995d2c242ff34fe38c4ce12fc05a6e231c3b826a5f55b35e1fa55` | 6433 |
| `scripts/validate_generic_class_base_recheck.py` | `c42681ec95a4ce2a4a0424c83c4d4f897e4eb9f1df29dd45001176ae9e461dfb` | 6585 | `ce587ba478848a04bfa0c94b7b9e81292b5559e748f2cd0b6c2f9da45a6c4ccc` | 6660 |
| `scripts/validate_go_loop_deferred_close_recheck.py` | `98a96f47640a16595a7bbaa0270c16d33d209b7fcffe3732ab3af844add36534` | 6625 | `2b64e119870ada19a043500d4f8fae5aa168a354762202506b45341846e659ee` | 6693 |
| `scripts/validate_precondition_txorigin_recheck.py` | `555c4a52538821930c62f33ebf03d641e1fb1b01e279ac152270f9bc5e569a56` | 5441 | `3d12febb31b0646c1d074d50ca7fe6d301264cbab565c745be2d3ac47e59563b` | 5509 |
| `scripts/validate_prompt_round2_recheck.py` | `9f576049f0b0529611eb8cdcdd009317f58d01b6182e9924c21f8cc1e98cea2b` | 10644 | `7ffad34d0a48b5497351cf7fa436cc3cfcd3eea4bdd840851ca30bef29007782` | 10336 |

The pinned artifacts in the original reports — evidence bundles, producer
manifests, patch files, metrics JSONs — are untouched. Only the
consumer-side *validation scripts* changed, for read containment.

## Valid-output byte-exactness proof

The migration is behavior-preserving on committed valid evidence: the full
`compute()` output of each validator was compared byte-for-byte between
origin/main `cfc2c093b01eabb06d79a853cb21728063a720a2` (clean worktree) and
the R2b branch head, including the tar-extraction paths in error-swallow,
exception-join, fresh-distinctness, generic-class-base,
go-loop-deferred-close and precondition-txorigin, and the cross-tree
prompt-strengthening reads in fa-correction. All ten validators produce
identical output. Committed evidence trees contain no symlinks or
non-regular files, so the hard-stop pregate is inert on valid evidence.

## Relationship to the original reports

- `docs/analysis/2026-12-07-error-swallow-consumer-recheck.md` — digest-pin section intact; its script pin is the historical identity at publication.
- `docs/analysis/2026-12-07-generic-class-base-consumer-recheck.md` — digest-pin section intact; its script pin is the historical identity at publication.
- `docs/analysis/2026-12-07-go-loop-deferred-close-consumer-recheck.md` — digest-pin section intact; its script pin is the historical identity at publication.
- `docs/analysis/2026-12-07-precondition-txorigin-consumer-recheck.md` — digest-pin section intact; its script pin is the historical identity at publication.
- `docs/analysis/2026-12-06-prompt-round2-consumer-recheck.md` — digest-pin section intact; its script pin is the historical identity at publication.

None of the reports are modified. Consumers re-verifying with the current
scripts must expect the current digests above; the original pins are
historical identity, not pins of the current scripts.

## Digest pins for this addendum

Raw artifact digests this document derives statements from (sha256):

| artifact | sha256 | bytes |
|---|---|---:|
| `scripts/validate_error_swallow_recheck.py` (current) | `26d43f0f7d8995d2c242ff34fe38c4ce12fc05a6e231c3b826a5f55b35e1fa55` | 6433 |
| `scripts/validate_generic_class_base_recheck.py` (current) | `ce587ba478848a04bfa0c94b7b9e81292b5559e748f2cd0b6c2f9da45a6c4ccc` | 6660 |
| `scripts/validate_go_loop_deferred_close_recheck.py` (current) | `2b64e119870ada19a043500d4f8fae5aa168a354762202506b45341846e659ee` | 6693 |
| `scripts/validate_precondition_txorigin_recheck.py` (current) | `3d12febb31b0646c1d074d50ca7fe6d301264cbab565c745be2d3ac47e59563b` | 5509 |
| `scripts/validate_prompt_round2_recheck.py` (current) | `7ffad34d0a48b5497351cf7fa436cc3cfcd3eea4bdd840851ca30bef29007782` | 10336 |

The original-script digests are independently restatable from the git object
store at commit `cfc2c093b01eabb06d79a853cb21728063a720a2` and match the
pinned values in the original reports quoted above. A regression test
(`tests/test_r2b_pinlist_read_closure.py::test_addendum_current_pins_match_committed_bytes`)
recomputes the current pins from committed bytes.
