# R2c consumer-pinlist containment script drift — transparent addendum

This addendum documents deliberate script drift caused by the R2c
CONSUMER_PINLIST read-closure migration (tar/archive-heavy batch). It exists
because four historical analysis reports pin script sha256 digests that no
longer match the migrated scripts. The historical reports are immutable
evidence and are **not** edited; their pins describe the script identities
*at their original publication time* and remain valid as historical identity
records. This addendum follows the same transparency pattern as the R2a/R2b
addenda.

## What drifted and why

The R2c batch migrated `CONSUMER_PINLIST.sha256` validation in fourteen
validators onto the merged generic `evidence_containment.consumer_pinlist_verify`
helper, and routed all tar member iteration through the new
`evidence_containment.safe_tar_members` lexical closure (strict relpath +
duplicate member detection before keying or extractfile; in-memory only, no
filesystem extraction). Four of the migrated scripts are the subjects of
digest pins in historical consumer-recheck reports (the other ten migrated
scripts are not pinned in any docs/analysis report; verified by scanning all
docs for their pre-migration digests):

| script | original pinned sha256 (historical identity) | original bytes | current sha256 after R2c migration | current bytes |
|---|---|---:|---|---:|
| `scripts/validate_resource_lifecycle_recheck.py` | `63fdc270116555d75d43f0f3051a2aa11646ebb65ca4e8845e15bd84921a9e44` | 6601 | `49b7f9dfa1dc2d88ed92310d6034d2999be569c0301786e436977122f4801e2b` | 6310 |
| `scripts/validate_sequence_subclass_recheck.py` | `b356fb7b69f0571ddedbe9eca82db6ecefb1a531d848a2dcb2ef7a244d9d39dd` | 5557 | `1537eae467920570933059d15af6a67b464d035920ece0e741425e6fe1f3a531` | 5266 |
| `scripts/validate_solidity_division_recheck.py` | `4197aba070672d6f602cb81c8c8a90d370e7ee5f47b9dbee1ad6b1a001972405` | 6595 | `a7b70191f4528471f2c6976c458495137acab1953d13656131d503d92565c8ec` | 6304 |
| `scripts/validate_specimen1713_recheck.py` | `27d964c64ec217f909a2153bc74dfd8381e960a3a025597a0ae7d1018be53dd6` | 6714 | `d323198054d489545b7a8e693c803d5821d85555d313d01d3ce92edf04a9fcae` | 6437 |

The pinned artifacts in the original reports — evidence bundles, producer
manifests, patch files, metrics JSONs — are untouched. Only the
consumer-side *validation scripts* changed, for read containment.

## Valid-output byte-exactness proof

The migration is behavior-preserving on committed valid evidence: the full
`compute()` output of each validator was compared byte-for-byte between
origin/main `70df941f6d171cb441292e666c07b05a70dc1037` (clean worktree) and
the R2c branch head, including all tar extraction paths and the cross-tree
lean-phase4-scan archive consumption in lean-unknown-taxonomy. All fourteen
validators produce identical output (combined canonical sha256
`3a113f4025d1ed8eae90e4bce5879d3794d2b7f4fc703b56d4a0e7cf903f1272` on both
sides). Committed evidence trees contain no symlinks or non-regular files,
so the hard-stop pregate is inert on valid evidence.

## Relationship to the original reports

- `docs/analysis/2026-12-07-resource-lifecycle-consumer-recheck.md` — digest-pin section intact; its script pin is the historical identity at publication.
- `docs/analysis/2026-12-06-sequence-subclass-consumer-recheck.md` — digest-pin section intact; its script pin is the historical identity at publication.
- `docs/analysis/2026-12-07-solidity-division-consumer-recheck.md` — digest-pin section intact; its script pin is the historical identity at publication.
- `docs/analysis/2026-12-07-specimen1713-consumer-recheck.md` — digest-pin section intact; its script pin is the historical identity at publication.

None of the reports are modified. Consumers re-verifying with the current
scripts must expect the current digests above; the original pins are
historical identity, not pins of the current scripts.

## Digest pins for this addendum

Raw artifact digests this document derives statements from (sha256):

| artifact | sha256 | bytes |
|---|---|---:|
| `scripts/validate_resource_lifecycle_recheck.py` (current) | `49b7f9dfa1dc2d88ed92310d6034d2999be569c0301786e436977122f4801e2b` | 6310 |
| `scripts/validate_sequence_subclass_recheck.py` (current) | `1537eae467920570933059d15af6a67b464d035920ece0e741425e6fe1f3a531` | 5266 |
| `scripts/validate_solidity_division_recheck.py` (current) | `a7b70191f4528471f2c6976c458495137acab1953d13656131d503d92565c8ec` | 6304 |
| `scripts/validate_specimen1713_recheck.py` (current) | `d323198054d489545b7a8e693c803d5821d85555d313d01d3ce92edf04a9fcae` | 6437 |

The original-script digests are independently restatable from the git object
store at commit `70df941f6d171cb441292e666c07b05a70dc1037` and match the
pinned values in the original reports quoted above. A regression test
(`tests/test_r2c_pinlist_read_closure.py::test_addendum_current_pins_match_committed_bytes`)
recomputes the current pins from committed bytes and parses the table rows —
script name, sha256 and byte count must match as a triple, not merely appear
as substrings.
