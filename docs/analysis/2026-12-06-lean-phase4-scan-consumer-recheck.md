# Lean Phase 4 scan consumer recheck

Date: 2026-12-06
Status: v0.7.4 readiness evidence recheck; no semantic correctness or proof-adequacy verdict.

## Independent result

mumei-lean#180 vendors the Phase 4 standard-library scan and structural axiom audit raw outputs. The consumer archived those bytes as a binary tarball, then independently validated the producer `SHA256SUMS` inventory in memory: 127/127 entries match, with no unexpected entries under the evidence root.

The scan manifest independently recomputes to 59 modules and 356 atoms. Per-certificate atom counts and status/Z3-result distributions match the manifest for every module. Aggregate totals are exactly 350 `verified`/`unsat`, 3 `unknown`, 0 failed, and 3 `skipped`; the report's headline counts are byte-verified under the recorded serial/cache-off procedure.

The structural axiom audit independently reads as 8/8 passed entries with exactly the single axiom `propext` and no disallowed axioms in the live lane. The negative-control file contains the same 8 declaration names, 8/8 passed, with empty axiom lists, preserving lane separation rather than laundering the negative control into live evidence.

## Remaining boundary

This validates byte integrity, manifest/certificate aggregate consistency, and axiom-audit lane separation only. It does not execute Lean, replay the scan, inspect compiler correctness, establish proof adequacy or scanner exhaustiveness, and makes no approval/productivity/outcome-quality claim.
