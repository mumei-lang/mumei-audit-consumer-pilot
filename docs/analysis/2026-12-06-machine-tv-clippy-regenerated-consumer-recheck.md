# Machine-TV regenerated clippy consumer recheck

Date: 2026-12-06
Status: v0.7.4 readiness evidence recheck; no correctness verdict.

## Independent result

mumei#1705 extends the Machine-TV bundle to 34 artifacts: 32 original and exactly two regenerated artifacts (`1688-clippy.log` and `1701-clippy-full.regenerated.log`). The consumer independently validated manifest sha256 `988499ec74588c259cf0a8ce18be4a179264b9dd37d3714868977b634ff5b686` with zero digest mismatches.

The original #1701 clippy prefix remains byte-identical to pin `281ee64a89e9ce92aac403f839a4888d6c19f5b85d04515d7780776be29b5814` and still lacks `Finished`. The regenerated full log is byte-identical to `863dd4b4f2531a00e07597bc505534c5b9e95417eef2cb08507902a8b2e38db9`, is 8,198 bytes, and contains both `Finished` and `Exit code: 0`.

Therefore the only new established fact is that the documented rerun completed with exit code 0 in the recorded bytes. The original #1701 clippy run completion remains `not_established`.

## Boundary

This establishes byte integrity, regenerated/original separation, and recorded-output parsing only. It is not translation correctness, semantic equivalence, adequacy, defect absence, approval, productivity, reliability, or outcome quality.
