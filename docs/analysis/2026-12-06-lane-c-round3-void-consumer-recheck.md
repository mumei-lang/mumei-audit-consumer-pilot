# Lane C round 3 void-run consumer recheck

Date: 2026-12-06
Status: v0.7.4 readiness evidence recheck; no Lane C result or detection-quality verdict.

## Independent result

The consumer vendored the complete raw round-3 evidence directory (160 producer-manifest entries) and validated every SHA-256 and byte count in `MANIFEST.sha256` plus the consumer pin list. The run pins show temperature `0`, 21 specimens, mumei-demo `59f3d5d442a2996344772ba30d1d38c0cfc7975f`, and mumei-agent `f971acceda5001676d0084606ad6fd69eb337786`.

From the vendored `audit.json` bytes, the consumer independently recomputed the documented call pattern: only 5 specimens have LLM calls in every report, while 14 specimens have no LLM call. The per-specimen planted/fixed call counts match all 21 rows in the producer's table. The raw `summary.json` remains a pre-failure raw artifact, not a Lane C result.

The void declaration is supported as evidence consistency: the pre-registration contains the provider-wide failure rule, and the report explicitly declares the round void, does not use its counts, does not resume/re-run it, and discloses both the selection effect and silent deterministic fallback. This does not validate mumei-agent implementation behavior beyond the recorded artifact bytes.

## Boundary

This recheck establishes byte integrity, call-count recomputation and void-decision consistency only. It establishes no Lane C measurement result, defect-detection quality, implementation correctness, approval, productivity, or outcome quality.
