# Machine-TV instruction-stream consumer validation design

Date: 2026-12-06
Status: docs-first consumer-side design only; implementation prohibited

## Boundary

This design prepares consumer validation fixtures/machinery for the producer-side phase-2 Machine-TV independent ISA semantics pilot. It does not implement the stream schema, execute Machine-TV, verify ISA correctness, or claim translation correctness, hardware equivalence, soundness, adequacy, semantic equivalence, defect absence, build provenance, or outcome quality. v0.7.4 readiness only.

## Producer artifact dependency

The consumer lane must wait for an additive producer artifact named `machine-tv-instruction-stream/v0` with the exact phase-2 fields: schema/version, object and byte-window digests, optional symbol identity, ISA profile, instruction entries, outside-profile reasons, and boundary text. A missing artifact is `not_established`, never inferred from a native bundle or producer prose.

## Consumer fixture plan

1. **synthetic positive fixture**: a tiny consumer-owned object window with two or three deterministic integer/control-flow instructions, exact offsets/lengths/bytes, digest-pinned stream bytes, and complete operand/flag metadata.
2. **outside-profile fixture**: one otherwise well-formed stream containing an unsupported vector/system/concurrency form and an explicit `outside_profile_reason`.
3. **digest mutation fixture**: valid stream metadata with one mutated object/window/instruction byte digest; validation must fail closed.
4. **schema mutation fixtures**: duplicate JSON keys, missing exact keys, unknown control-flow kind, non-contiguous byte offsets, negative/invalid operand width, and absent boundary text.
5. **real-data fixture, later**: vendored producer stream plus producer commit/object digest after the first producer implementation exists. It must be additive and versioned by exact producer commit.

## Consumer validator requirements

The future validator should mechanically verify only structure and linkage:

- strict JSON duplicate rejection and exact schema keys;
- object/window digest and byte-count recomputation when bytes are consumer-held;
- instruction byte slices exactly reconstruct the declared byte window without overlap, gap, reordering, or dropping;
- mnemonic class/control-flow/operand-width/flags/memory-operand vocabularies are closed;
- unsupported instructions have explicit outside-profile records rather than guessed semantics;
- implementation identity/version strings are pinned as opaque provenance, never trust evidence;
- cross-check reports, when they exist, exactly cover declared evaluations and use only `agree`/`diverge`/`unknown`/`outside_profile`/`decode_failure` outcomes;
- divergences pin stream digest, initial state, implementation ids, and first diverging instruction;
- missing build/object provenance or missing real artifact bytes is `not_established`.

## Independent consumer re-check policy

The consumer must not import or execute producer Machine-TV code as part of byte validation. It may reimplement byte-window slicing, digest computation, JSON schema checks, and accounting locally. Execution semantics comparison remains outside the initial consumer validator unless a separate independent reference implementation is explicitly authorized.

## Join to existing evidence

When a real stream exists, add an evidence-join edge only for digest/content linkage among native object bytes, instruction stream, and any comparison report. Absence of execution logs, build provenance, or semantics provenance remains unresolved. Agreement counts are process evidence only; they are not correctness or semantic-equivalence evidence.

## Minimal implementation sequence after producer artifact exists

1. additive schema validator plus synthetic fixtures;
2. vendored real-stream byte capture with exact producer commit/digest;
3. fail-closed structural validation report committed as consumer evidence;
4. optional evidence-join artifact linking object bytes to stream and comparison report;
5. only then consider independent transition-accounting replay, as a separately scoped implementation.

## Non-goals

No production acceptance change, no ISA completeness claim, no CPU/hardware equivalence claim, no producer implementation correctness claim, no exhaustive x86-64 model, and no v1.0 target framing.
