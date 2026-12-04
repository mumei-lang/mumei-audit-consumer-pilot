# Offline consumer validation of migration decision evidence (#100) — fixture-only slice

## What this establishes

Independent consumer-side re-validation of the migration human-decision
evidence chain: schema shape, strict JSON (no duplicate keys), provenance
URL shape, actor policy binding against the pinned vendored policy, body
digest recomputation, packet binding recomputation, lane/row targeting,
affected-row existence, laundering vocabulary scan, and the
fixture-vs-retrieval-recorded distinction. Every digest is recomputed from
vendored bytes by consumer-owned code — no producer script is imported or
executed.

## Honest boundaries

- **fixture-only**: the vendored event record is the producer's synthetic
  test fixture. It validates as `fixture_only_validated` — machinery
  evidence, NEVER real externally verified human authority. No real
  migration row may close on it.
- **real decision absent**: mumei-demo#561 carries no qualifying human
  decision comment. That absence is `missing_evidence`/`not_established`
  in this lane — never success. This issue (#100) is not closed by this
  slice.
- **retrieval-recorded is acquisition evidence only**: even when a real
  retrieval-recorded event eventually validates as `verified`, that
  establishes internal and digest-wise consistency of the vendored chain —
  never that GitHub or the human actually produced the content, and never
  approval/correctness/adequacy/semantic equivalence.
- laundering vocabulary (approval/correctness/adequacy/equivalence claims)
  inside decision-bearing content fails closed — a decision is a
  business/domain decision record and nothing more.

## Remaining unverifiable without stronger evidence

Live external retrieval comparison, transparency-log style evidence, and
any claim about the human's actual intent are out of scope here; the live
retrieval mode of #100's scope remains future work and would classify
transport freshness separately from offline validation.
