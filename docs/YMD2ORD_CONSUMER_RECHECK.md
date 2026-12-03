# Independent consumer re-check of the `_ymd2ord` evidence pack

`scripts/recheck_ymd2ord_pack.py` re-checks the pinned `mumei-demo`
migration evidence pack for `dateutil.tz._tzfile._CalendarOffset._ymd2ord`
with consumer-owned validation logic. It never invokes a producer script.

## What is independent, what is trusted

**Independent consumer recomputation** (no trust in producer software):

- artifact sha256 digests, recomputed byte-for-byte;
- ordinal arithmetic: two implementations written/owned here — direct
  proleptic Gregorian arithmetic in the harness and the Python standard
  library `datetime` — cross-checked against each other at boundary cases
  (epoch, pre-epoch, leap, century, 400-year, rollover) in the test suite;
- structural consistency of the requirement matrix, domain decisions and
  mutation matrix (vocabulary, expectation/sensitivity agreement, pre-image
  anchoring, exactly-one fidelity-gap row);
- vacuity inspection of the weak `true/true` provenance artifact.

**Trusted only when explicitly supplied**: `mumei verify` and the mutation
control rerun execute the `--mumei-bin` binary. That binary is a trusted
input — a compromised binary could report anything. When no binary is
supplied both checks are `not_established`: never a failure, never silent
success.

**Never established by this harness**: host semantic equivalence,
business/domain adequacy, assumed constructor correspondence, invalid-date
host behavior, the pre-1970 contract domain. Pre-1970 observation rows are
reported as finite observations outside the reviewed contract even when
extended arithmetic happens to agree with them.

## Running

```bash
python3 scripts/recheck_ymd2ord_pack.py --pack-dir evidence/ymd2ord-pack --json
python3 scripts/recheck_ymd2ord_pack.py --pack-dir evidence/ymd2ord-pack --mumei-bin /path/to/mumei --json
python3 -m pytest tests/test_recheck_ymd2ord_pack.py -q
```

`scripts/fetch_ymd2ord_pack.py` is the thin optional acquisition step that
re-downloads the pinned bytes from the recorded producer revision. It is
outside the verifier core; the digest pins are the integrity boundary for
whatever it fetches.

## Provenance

`evidence/ymd2ord-pack/PINNED_SOURCE.json` records the producer revision
(`mumei-lang/mumei-demo` commit `887572d12cf002c1bce48a4e3bbcdc0fa44de771`).
The basename mapping from producer repo-relative paths is a consumer-side
decision documented in the harness.
