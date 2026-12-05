# Round-4 replay sidecar producer requirements

Date: 2026-12-05
Status: consumer-side requirements definition for future producer packaging; not correctness, adequacy, approval, verifier-correctness, or semantic-equivalence evidence

## Purpose

Round-3 demonstrated that a replay sidecar can close exact binary replay when it carries executor bytes, port bytes, witness inputs, invocation contracts, and runtime closure. Round-4 should generate that sidecar as part of producer packaging rather than reconstructing it manually after measurement. This document defines the consumer requirements for that integration.

## Normative terms

- **MUST** means absence makes the sidecar `missing_evidence` or invalid for consumer exact replay.
- **SHOULD** means absence requires an explicit documented limitation and prevents the corresponding evidence claim, but may not block unrelated bundle lanes.

## Must requirements

1. **Schema and boundary**
   - MUST declare a stable schema identifier and exact top-level key set.
   - MUST state that the sidecar is replay-exactness evidence only and must not claim correctness, adequacy, approval, detection, resolution, separation, semantic equivalence, verifier correctness, build provenance, or cross-platform determinism.
   - MUST use strict JSON: no duplicate keys, no non-finite numbers, exact digests and byte counts where present.

2. **Target binding**
   - MUST bind the final accepted bundle tarball sha256, frozen plan digest, producer repository, and exact manufacturing revision.
   - MUST record superseded sidecar/bundle digests when a packaging-only correction occurs.
   - If the target bundle is superseded without measured-byte changes, the sidecar MUST either bind the final tarball or carry an explicit supersession-aware measured-byte binding rule.

3. **Executor closure**
   - MUST include executor binary bytes or a content-addressed byte supply with sha256 and byte_count.
   - MUST preserve or specify executable mode.
   - MUST record executor version and source commit without treating them as build provenance proof.
   - MUST match the frozen plan executor pin exactly; mismatch means the binary never executes.

4. **Runtime closure**
   - MUST pin every runtime input that can change verifier output, including the exact Z3 shared library bytes or digest when dynamically linked.
   - MUST include sha256 and byte_count for each runtime library.
   - MUST specify linker names and any required symlink/rename rule, such as `libz3.so` being linked as `libz3.so.4`.
   - MUST specify loader environment exactly, including `LD_LIBRARY_PATH` or an equivalent hermetic runtime-root rule.
   - MUST not rely on system library resolution or whatever happens to be installed on the consumer machine.
   - MUST declare OS, architecture, and libc assumptions narrowly; this is a compatibility statement, not cross-platform determinism evidence.

5. **Invocation closure**
   - MUST specify exact argv order matching measurement machinery, currently `verify --json case.mm` for row verification.
   - MUST specify input filename, clean working directory, timeout, stdout format, environment isolation, and cache/proof-store isolation.
   - MUST specify whether `HOME` is fresh-empty per invocation or per measurement run; ambiguity is invalid for exact replay.
   - MUST record operational normalization such as `chmod +x` if archive metadata cannot be relied on.

6. **Measured-row closure**
   - MUST cover exactly the measured rows in the final reports: no missing rows, no extra rows.
   - MUST provide buggy/fixed port bytes or content-addressed equivalents for every measured row.
   - MUST pin each port byte artifact with sha256; byte_count SHOULD also be present for transport diagnostics.
   - MUST provide witness manifest and replay-input bytes needed by the measurement pipeline, with sha256 and byte_count.
   - Missing rows or inputs are `missing_evidence`, never successful partial replay.

7. **Transfer integrity**
   - MUST record sidecar tarball sha256 and byte_count before announcement.
   - MUST compute those values only after the writer has fully closed the archive.
   - MUST verify the uploaded object by downloading or rereading the stored artifact before announcing it.
   - MUST treat sha256 mismatch, gzip EOF, tar EOF, nesting, or file-count mismatch as rejection, never as a warning.

8. **Packaging structure**
   - MUST have a flat documented root layout.
   - MUST not nest a second complete bundle or sidecar tree inside the first.
   - MUST include a manifest at a fixed root-relative path.
   - SHOULD include a machine-readable file inventory so consumers can detect missing or unexpected files before interpretation.

## Should requirements

1. **Hermiticity evidence**
   - SHOULD state whether replay was tested with system libraries masked or otherwise absent.
   - SHOULD record the loader resolution path observed during the smoke replay.

2. **Smoke replay**
   - SHOULD run at least one canary row during packaging and attach a redacted result.
   - SHOULD run all measured rows when runtime cost permits; if not, the unexecuted rows remain replay `missing_evidence` even when inputs are closed.

3. **Redacted replay result**
   - SHOULD persist a consumer-facing replay report that omits outcome values unless outcome distribution is intentionally public.
   - SHOULD report only row keys, rendered digest agreement, transcript agreement, runtime closure proof, and problems.

4. **Portability honesty**
   - SHOULD distinguish `producer_declared_deterministic` from machine-verified cross-platform stability.
   - SHOULD include known runtime-sensitive dependencies explicitly rather than broad platform claims.

5. **Operational size policy**
   - SHOULD keep large executor/runtime bytes out of git when content-addressed external storage is available.
   - SHOULD persist manifests, digest records, and redacted replay reports in git as reviewable evidence metadata.

## Round-4 packaging integration minimum

For round-4, producer packaging SHOULD emit these artifacts in one pass after measurement freeze and before announcement:

1. evidence bundle tarball;
2. replay sidecar tarball;
3. manifest/digest inventory for both;
4. post-upload sha256 and byte-count reconciliation record;
5. one-row smoke replay result or explicit `missing_evidence` status.

The consumer can then independently verify byte identity, closure, coverage, runtime resolution, and replay agreement without producer-side reconstruction.

## Acceptance boundary

Consumer acceptance of a sidecar means only that the supplied bytes close the declared replay inputs and reproduce recorded verifier transcripts under the pinned runtime. It never upgrades the measurement outcome into correctness, adequacy, approval, live defect detection, verifier correctness, resolution, separation, or semantic-equivalence evidence.
