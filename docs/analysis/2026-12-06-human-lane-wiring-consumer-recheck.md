# Human lane wiring consumer re-check

Date: 2026-12-06. Scope: production wiring evidence only; no correctness, adequacy, false-alarm-zero, semantic-equivalence, approval, or outcome-quality claim.

## Raw artifact digest pins

| artifact | sha256 | bytes |
|---|---|---:|
| merge patch | `2a68e1bc2d5c7bf24a13f23d5060be438056fcf455d16cd04bc5747829081444` | 3382 |
| direct probe | `27134545ce828ab5dde4cf0feba27c6450a2902b045bc4c0f3cf5afa1bc865c1` | 734 |

## Independent result

The #1678 patch scope is exactly the producer regression test and analysis document; no JSON, SARIF, schema, or gate file changed. The regression test uses the production `_finalize_audit_result` and `_format_result(result, "human")` path and asserts verified count 1, hypothesis count 0, explicit boundary text, and fingerprint rendering. The producer document correctly identifies the #318 byte-identical captures as pre-#1672-pin evidence.

The consumer executed the exact pinned regression test at merge commit `88b124fd769f4aa5a078437dcd8e6ed7c95b389d`; the recorded direct probe exited 0 with `1 passed`. This is an environmental direct probe, not byte-reproducible proof of behavior in every environment. It supports the narrow claim that current production wiring already exposes lane separation in default human output; it does not prove correctness or adequacy.
