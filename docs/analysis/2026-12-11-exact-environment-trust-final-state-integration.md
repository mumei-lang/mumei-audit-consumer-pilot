# Exact-environment replay trust final-state integration

Date: 2026-12-11.

## Scope

`metrics/consumer-trust-report/v1.json` previously still described all five
exact-executor replay links as `narrowed_but_gap_remains`, even after
`metrics/independent-reverification-edge-reduction/v0.json` independently
validated behavioral normalized-transcript replay. This addendum integrates
that newer evidence into the trust report final-state overlay without rewriting
the original iteration2 rows, producer artifacts, or historical reports.

The update is strictly additive in evidentiary meaning. It does not claim that
the original executor bytes have been recovered, that original raw stdout bytes
have been reconstructed, or that replay establishes correctness, semantic
equivalence, detection quality, adequacy, approval, productivity, or production
acceptance.

## Result

For the five lanes `round4`, `round5`, `round6`, `round7-naturalistic`, and
`round7-protection`, the final-state entries now use:

- `resolution_state: resolved_at_behavioral_replay_level`
- `counts_as_current_gap: false`

The inventory therefore has five execution-log links resolved only at post-hoc
chain-linkage level, five exact-environment links resolved only at behavioral
replay level, zero links narrowed-but-still-open, and zero links counted as
current gaps. `fully_closed_without_residual_boundary` remains zero.

Zero current gap count does **not** mean original-capture or original-binary
authenticity was recovered. It means that the specific trust-report links are no
longer open at the level independently supportable by current byte-pinned
evidence. Each entry retains its residual boundary.

## Exact evidence boundary

The validated exact-environment replay lane is behavioral normalized-transcript
replay under:

- source-rebuild executor sha256 `152eff866d129c284bd147221274702a4c7cb5e476768298d11e9f0774d5ffe0`;
- executor source commit `edc25008959581e34374a82fdf92a053106488ad`;
- z3 `libz3.so.4` sha256 `a39c876972b15a059ebe005885e7cc419951cf17ce41a615585ce097cc2c1aa4`.

It covers 185/185 measured rows: 34/34 round4, 31/31 round5, 31/31 round6,
60/60 round7-naturalistic, and 29/29 round7-protection. It is not original
executor byte authenticity: the original executor bytes are unavailable and the
rebuilt executor differs from the original executor pin. It is also not complete
raw stdout recovery, because the row evidence stores normalized transcripts
rather than complete original stdout bytes.

## Supersession note

Historical reports dated 2026-12-06 and 2026-12-07 accurately describe the
state before this integration and are not rewritten. For current trust-report
state, this document and the regenerated `metrics/consumer-trust-report/v1.json`
supersede only the stale final-state conclusion that fresh exact-environment
re-execution was absent. They do not supersede any historical measurement row,
original artifact digest, or boundary statement. A later mechanical digest
rebinding in this table reflects integration of forward preflight evidence into
`metrics/independent-reverification-edge-reduction/v0.json`; it does not change
any exact-environment replay row, resolution state, or residual boundary.

## Digest pins

Raw artifact pins use sha256 with byte length in parentheses.

| artifact | sha256 (bytes) |
|---|---|
| `metrics/consumer-trust-report/v1.json` | `f2ba4f648894577b8c27d765713b6a48afb75016b5ec0a72e60eeb006b44f107` (34686) |
| `metrics/independent-reverification-edge-reduction/v0.json` | `f686d9212a1abb8d19f6d48d7b593739cafd414538a5ff8495b30e60191b3b8c` (21704) |
| `evidence/iteration2-exact-environment-replay/SUMMARY.json` | `cc2e2aaaccc7b04dedf0c4a5684e118386ba9b0910d15f44ac75145f00407c4a` (812) |
| `evidence/iteration2-exact-environment-replay/round4.json` | `7e4d33f76a679e164772b7873aa31280be982c4fe8767bd72b1bb18030581bd3` (26820) |
| `evidence/iteration2-exact-environment-replay/round5.json` | `a1f419ec1a28f4464663872ba4fabc5beabf3eb9ed3dc2980ba0a7018dd1c340` (24588) |
| `evidence/iteration2-exact-environment-replay/round6.json` | `dbc6141f164d6fa02a35bc9fa939c3317c8e41f656fc771b32b31bdd42bc4817` (24584) |
| `evidence/iteration2-exact-environment-replay/round7-naturalistic.json` | `d3b40cb9680e519957e8b14331c48fdcf09e1227b52a1d174f1ebac272cc639f` (46179) |
| `evidence/iteration2-exact-environment-replay/round7-protection.json` | `e034408965d611fe3caef8ed39ebbc69199e731bad04e3cbbe1262ff4f25986b` (23099) |

Validation command:

```bash
python3 scripts/validate_consumer_trust_report_v1.py . metrics/consumer-trust-report/v1.json
```

Expected result: `outcome: verified`, `problems: []`.
