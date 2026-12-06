# Sequence-subclass remeasurement consumer recheck

Date: 2026-12-06. Consumer-pilot independently rechecks mumei-agent#1694 from vendored bytes. This is byte and row-presence recomputation only; it is not correctness, adequacy, precision, recall, false-alarm-zero, defect absence, approval, productivity, or outcome-quality evidence.

## Result

`scripts/validate_sequence_subclass_recheck.py` returns `verified` for `metrics/sequence-subclass-recheck/v0.json`.

Independent results:

- archive/internal manifest pins match exactly; all 50 internal artifact-hash entries match their member bytes;
- packaging 190→190, requests 134→134, click 176→176, urllib3 167→167;
- dateutil 337→332, with exactly 5 removed coverage fingerprints, 0 added fingerprints, and 0 verification-status transitions;
- extraction status is `full` in both sides for all five repositories.

## Producer patch digest

`patch_digest_input = git diff --binary --full-index a61335f4368f06a0c66ff71966b09d4be94b9d48^1 a61335f4368f06a0c66ff71966b09d4be94b9d48`

- patch sha256: `6a4de953b8fde0165f7b1d64022cd05f2ff341b1c007d3f7aebba2a009a69bec`
- bytes: 909769
- git blob sha: `ec4a6c992111588a68a705496a5bb5ec572bc091`

## Digest pins

| artifact | sha256 | bytes |
|---|---|---:|
| `metrics/sequence-subclass-recheck/v0.json` | `b192c92a084f4deeabc5336b5ef394765def57e2d7068f577631a65f7d8ea2bf` | 2937 |
| `scripts/validate_sequence_subclass_recheck.py` | `b356fb7b69f0571ddedbe9eca82db6ecefb1a531d848a2dcb2ef7a244d9d39dd` | 5557 |
| `evidence/sequence-subclass-recheck/sequence-subclass-remeasurement.tar.gz` | `4bfd93936cecdd38ef00d63aa88370dbc4bff644f0ba91306b303abd139c21ac` | 706726 |
| `evidence/sequence-subclass-recheck/agent-1694.patch` | `6a4de953b8fde0165f7b1d64022cd05f2ff341b1c007d3f7aebba2a009a69bec` | 909769 |
