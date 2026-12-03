# Payment-readiness consumer recheck boundary

`scripts/recheck_payment_readiness.py` validates the vendored payment-ledger
readiness packaging (mumei-demo#539/#540) entirely consumer-side. Producer
scripts never execute; artifacts are parsed as data only.

## What is established

- the vendored bytes match the producer commit recorded in `PINNED_SOURCE.json`
  (byte-for-byte, digest- and size-bound, fail-closed on omission, duplication,
  malformed shape, absolute/traversal paths)
- the report's digest-bound inputs resolve against the vendored bytes
- the requirements→traceability→validation→refinement-candidates digest chain
  is internally consistent, independently recomputed from vendored bytes —
  including the `requirements_sha256` root link in the traceability artifact
- the report stays inside its vocabulary: `ready_for_human_review` occurs only
  with the never-approval note, `semantic_equivalence` is `not_established`,
  boundary negations are present
- open business decisions (P1/P6/P7/L2/L6) are visible with decision or
  rationale text; unformalized rows (L3/L5) are modeling limitations, not
  business decisions
- traceability coverage and mutation sensitivity counts in the report match
  independent recounts of the vendored source artifacts — including the
  zero-linked-clause facts for REQ-P6/REQ-P7/REQ-L6/REQ-L3/REQ-L5 and the
  INSENSITIVE accepted controls M2/M7

## What is never established here

- approval — no human review exists; every approval state is unreviewed
- correctness, production adequacy, business adequacy
- host semantic equivalence — finite observations never upgrade
- traceability coverage as approval or correctness — coverage is a structural
  fact; zero coverage on open rows stays visible and is never hidden
- mutation acceptance as correctness — accepted/insensitive controls are
  finite sensitivity observations only

`ready_for_human_review` passing consumer validation means the producer
packaging is internally consistent and honestly bounded — nothing more.
