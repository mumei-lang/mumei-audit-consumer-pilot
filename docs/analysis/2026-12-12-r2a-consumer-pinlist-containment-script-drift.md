# R2a consumer-pinlist containment script drift — transparent addendum

This addendum documents deliberate script drift caused by the R2a
CONSUMER_PINLIST read-closure migration (PR #398). It exists because two
historical analysis reports pin script sha256 digests that no longer match
the migrated scripts. The historical reports are immutable evidence and are
**not** edited; their pins describe the script identities *at their original
publication time* and remain valid as historical identity records.

## What drifted and why

The R2a batch migrated `CONSUMER_PINLIST.sha256` validation in ten validators
onto the generic `evidence_containment.consumer_pinlist_verify` helper
(whole-root pregate hard-stop, pinlist read closure, strict lexical entry
validation, duplicate detection, file-set closedness, per-entry read
closure). Two of the migrated scripts are the subjects of digest pins in
historical consumer-recheck reports:

| script | original pinned sha256 (historical identity) | original bytes | current sha256 after R2a migration | current bytes |
|---|---|---:|---|---:|
| `scripts/validate_detector_batch_recheck.py` | `f66ff78e5443f6a29c5a2241141cb73df317f375b51301fe8b417eb443a17169` | 6588 | `37729a33ec5dc875f8caa569d71bab614b24ba624a492f0499b5d01c2a6d77a9` | 6660 |
| `scripts/validate_lane_c_round4_recheck.py` | `e4c94746a334e554ab76ef3b37546196adb02104602b2da225d652f27e2c233d` | 22308 | `3f6af7f21a740c328f494b6f62101c1c0744d06d12e6252c6b239856e7e56d79` | 22061 |

The pinned artifacts in the original reports — the evidence bundles,
producer manifests, patch files and metrics JSONs — are untouched. Only the
consumer-side *validation scripts* changed, and they changed for read
containment: previously, symlink/non-regular carriers inside a pinned
evidence tree (including byte-identical outside victim files) were consumed
as ordinary vendored bytes because the pinlist verification lacked strict
lexical path validation, pinlist read closure, per-entry read closure and a
whole-bundle pregate.

## Valid-output byte-exactness proof

The migration is behavior-preserving on committed valid evidence: the full
`compute()` output of each validator (the JSON-serialized problems/result
pair) was compared byte-for-byte between origin/main `74fcf75ac31d9cc4ea9a28ea03fdf9d5cdb638e9`
(checked out in a clean worktree) and the R2a branch head, including the
tar-extraction path in the detector-batch validator and the nested producer
manifest paths in lane-c rounds 2/3/4. All ten validators produce identical
output. The committed evidence trees contain no symlinks or non-regular
files, so the new hard-stop pregate is inert on valid evidence.

Consequently the original reports' conclusions — computed with the pinned
historical scripts — are reproduced identically by the migrated scripts.
The pins are not invalidated as evidence of what ran at the time; they are
simply not pins of the *current* scripts, and consumers re-verifying with
the current scripts must expect the current digests above.

## Relationship to the original reports

- `docs/analysis/2026-12-07-detector-batch-consumer-recheck.md` — digest-pin
  section intact; its script pin is the historical identity at publication.
- `docs/analysis/2026-12-06-lane-c-round4-consumer-recheck.md` — same.

Neither report is modified. This addendum is the transparent record of the
drift; future containment migrations that touch pinned scripts must add
their own addenda rather than editing the original pins.

## Digest pins for this addendum

Raw artifact digests this document derives statements from (sha256):

| artifact | sha256 | bytes |
|---|---|---:|
| `scripts/validate_detector_batch_recheck.py` (current) | `37729a33ec5dc875f8caa569d71bab614b24ba624a492f0499b5d01c2a6d77a9` | 6660 |
| `scripts/validate_lane_c_round4_recheck.py` (current) | `3f6af7f21a740c328f494b6f62101c1c0744d06d12e6252c6b239856e7e56d79` | 22061 |

The original-script digests are independently restatable from the git object
store at commit `74fcf75ac31d9cc4ea9a28ea03fdf9d5cdb638e9` (detector-batch
6588 bytes, lane-c-round4 22308 bytes) and match the pinned values in the
original reports quoted above.
