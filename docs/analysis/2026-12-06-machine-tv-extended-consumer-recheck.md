# Machine-TV extended evidence consumer recheck

Date: 2026-12-06
Status: v0.7.4 readiness evidence recheck; no correctness verdict.

## Independent result

The updated Machine-TV bundle combines mumei#1703 and mumei#1704. The consumer independently validated 33 manifest artifacts: 32 original and exactly one regenerated artifact (`1688-clippy.log`). The updated manifest digest matches `cdf382d7325ac664a63fcaeb429760dff14347a9e807ae30ca632a267d92b999` with zero digest mismatches.

For #1701, the llvm-objdump log matches the reported sha256 `05a8522d13a937ef8d6b33fa123a384e12a7c8dfab0dca87378b630ae3ccff02` and contains direct `callq` disassembly. The machine-TV cargo log matches the reported gzip pin and decompresses to bytes containing `286 passed; 0 failed`. The clippy log matches the reported sha256 `281ee64a89e9ce92aac403f839a4888d6c19f5b85d04515d7780776be29b5814`, but it is explicitly a 1,262-byte prefix that lacks a Cargo `Finished` line. Therefore clippy completion remains not established from these bytes even though the pinned prefix bytes are verified.

For #1702, the machine-TV log gzip matches the reported pin and decompresses to bytes containing `283 passed; 0 failed`.

## Boundary

This establishes only byte integrity, original/regenerated separation, and independent parsing of the recorded outputs. It does not establish machine translation correctness, semantic equivalence, implementation adequacy, defect absence, approval, productivity, reliability, or outcome quality. Passing test counts are recorded artifact contents, not fresh execution results.
