# reformulate consumer independent recomputation — 2026-12-04

Preparation machinery for future reformulate application lanes against the
mumei-demo#573 merged surface. Synthetic fixtures only — no real lane exists.

## What the consumer independently verifies

- **v2 command shape**: v0 keys + exactly `revised_clauses`, decision exactly
  `reformulate` — schema/decision mismatch fails closed both directions
- **revised_clauses exact shape**: exact keys per item, non-empty list, no
  duplicate (atom, clause_type), clause_type in {requires, ensures} — body is
  implementation content, schema-rejected; `;`/`body:`/`\natom `/padding in
  clause_text fails closed as structural corruption/injection. Independently
  re-implemented in `scripts/reformulate_independent.py` — never producer code
- **independent replacement recomputation** from vendored before/after spec
  bytes (single-file via spec_before/spec_after roles, multi-file via
  descriptor `spec_pairs`): exact mechanical splice per clause in command
  order; after bytes must match byte-exactly — everything outside replaced
  regions byte-invariant by construction; hidden/non-target edits fail
- **disclosure exactness/completeness**: application `clause_diffs` must match
  recomputed disclosures exactly — keyed by (spec_file, atom, clause_type),
  order-independent; omissions, extra entries, inaccurate before/after values,
  and duplicate keys (order-dependent ambiguity) all fail closed
- **mode agreement + contradiction**: spec_edit mode must be reformulated;
  claiming success with unlocatable/ambiguous atoms is contradiction → failed;
  recomputation impossible without contradiction → not_established
- **revalidation binding**: single-file — top-level spec_sha256/spec_unchanged
  per merged producer contract; multi-file — per_file[].spec_sha256 digest
  bindings, aggregated fabrication never accepted; verifier verdict itself is
  finite internal-consistency evidence only, never correctness

## Not verified

Replacement carries NO strengthening guarantee — adequacy/correctness of the
reformulation is the human decision's business/domain content, never machine
evidence. No retrieval/live mode; retrieval-recorded stays producer-declared
acquisition evidence. correctness/adequacy/approval/semantic equivalence/
business approval never claimed.

## Regression invariance

easter3 accept lane: identical 31-check surface, byte-identical boundary
wording. narrow synthetic tests unchanged. Reformulate checks appear only for
reformulate commands.
