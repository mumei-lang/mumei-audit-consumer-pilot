# Round-3 runtime-sensitive exact replay analysis

Date: 2026-12-05
Status: consumer-side analysis; not correctness, adequacy, approval, detection, resolution, separation, or semantic-equivalence evidence

## Scope

This note records the consumer-side runtime isolation finding from the round-3 exact-replay sidecar experiment. It covers only:

- digest and byte-count recomputation for sidecar-supplied bytes;
- exact coverage of the 26 measured rows by sidecar port entries;
- rendered-input digest agreement;
- raw verifier transcript agreement under a runtime library resolution;
- runtime-dependent replay failure modes and missing closure requirements.

It does not evaluate measurement outcome correctness, verifier correctness, implementation correctness, defect detection, semantic adequacy, approval, or semantic equivalence. Per-row outcome values are intentionally omitted here.

## Inputs independently checked

The supplied round-3 replay sidecar had these independently recomputed properties:

- sidecar tarball sha256: `50b5387efe39a1d18de6fb17a19e119eb26fc1d0c328545ecbfba3ddc46a7fa8`
- sidecar manifest sha256: `b8fcecbe45df3b3c4f681296c14a65cab9e2c441dc4898afd5215cbe38cceae2`
- executor sha256: `b2bc9b01808087994dac7b1642237d6a32d21aa291e4bfaabb4ce01c9f5bfe7f`
- executor byte count: `320588664`
- measured-row coverage: 26 rows, with no missing or extra port entries
- all port byte digests matched the sidecar entries and the bundle baseline pins
- the witness manifest and all replay-input digests and byte counts matched

The executor is a dynamically linked Linux x86-64 ELF. Its `NEEDED` entries include `libz3.so.4`; executor bytes alone therefore do not close the runtime input set.

## Runtime sensitivity isolation

The first replay attempt used the measurement row invocation shape but did not preserve the producer machine's Z3 loader resolution. On the consumer machine, the default loader resolved the system `libz3.so.4` installation. Under that runtime, replay produced transcript mismatches in 21 of 26 rows.

That mismatch was not adopted as evidence of fabricated or incorrect measurement transcripts. It was isolated as a runtime-resolution difference by forcing the Z3 4.14.1 runtime used for the successful experiment:

- runtime path: `/opt/z3-4.14.1/lib/libz3.so.4`
- independently recomputed runtime library sha256 on the consumer machine: `a39c876972b15a059ebe005885e7cc419951cf17ce41a615585ce097cc2c1aa4`
- loader environment: `LD_LIBRARY_PATH=/opt/z3-4.14.1/lib`

With that runtime resolution, all 26 measured rows had:

1. byte-identical rendered inputs as pinned by the row evidence digests; and
2. exact agreement with the row-evidence transcript objects, which exclude the measurement-time `seconds` field by the producer row-evidence contract.

This establishes a narrow replay fact: the recorded row transcripts are exactly reproducible from the pinned rendered inputs and pinned executor bytes when the dynamic Z3 runtime resolution is controlled. It does not establish that the transcripts are correct, that the verifier is correct, or that the original producer machine used the same runtime. It does make the initial mismatch explicable as runtime sensitivity rather than row-evidence inconsistency.

## Sidecar closure gaps

The supplied sidecar is sufficient for a manually corrected consumer experiment but is not a closed exact-replay input package. The following gaps must be corrected before the sidecar can be treated as self-contained exact-replay evidence:

1. **Runtime shared-library closure absent**: the exact `libz3.so.4` bytes or digest are not supplied or pinned. Other dynamic dependencies may also need declaration depending on the intended runtime profile.
2. **Loader environment absent**: the invocation contract does not specify `LD_LIBRARY_PATH`, an equivalent loader preload policy, or a hermetic runtime root.
3. **Executable mode not preserved**: the executor is archived as `-rw-r--r--`; the consumer had to set the execute bit before invocation. Byte identity is unaffected, but invocation is not directly reproducible from the archive metadata.
4. **Supersession binding stale**: the sidecar binds the original round-3 bundle tarball digest. The final corrected bundle has a different tarball digest even though measured bytes are unchanged. The sidecar needs either a final-bundle binding or an explicit supersession-aware measured-byte binding rule.
5. **Invocation argv order mismatch**: the sidecar declares `verify <case.mm> --json`, while the measurement machinery's row invocation is `verify --json case.mm`. The replay used the machinery order. Even if the CLI accepts both orders, an exact-replay contract must not leave argv order ambiguous.

## Recommended sidecar v1 requirements

A corrected replay sidecar should make runtime closure machine-checkable:

- exact executor bytes, byte count, executable mode requirement, sha256, source commit, and version;
- exact runtime shared-library entries with path, sha256, byte count, and SONAME;
- exact loader environment needed for resolution, including `LD_LIBRARY_PATH` or equivalent;
- a platform contract identifying OS/arch/libc expectations without claiming cross-platform determinism;
- exact argv order matching the measurement machinery;
- exact working-directory and environment isolation rules;
- exact target-bundle binding plus supersession-aware measured-byte binding when packaging-only corrections occur;
- exact coverage of every measured row, with missing rows always `missing_evidence`, never successful replay;
- explicit non-claims for correctness, adequacy, approval, detection, resolution, separation, semantic equivalence, build provenance, and verifier correctness.

## Consequence for consumer validation

The consumer replay lane must fail closed when runtime closure is absent or contradictory. It must not infer a runtime from whichever shared library happens to resolve on the consumer machine. A transcript mismatch under an unpinned runtime is `not_established` replay evidence, not a verified defect in the measurement evidence. Conversely, transcript agreement under a pinned runtime is exact-replay evidence only within the narrow boundary above.
