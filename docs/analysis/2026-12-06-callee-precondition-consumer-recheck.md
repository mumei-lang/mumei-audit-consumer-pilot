# Callee-precondition replay consumer recheck

Date: 2026-12-06
Status: v0.7.4 readiness evidence recheck; no correctness verdict.

The consumer independently validated the replay JSON, analysis document, and producer patch byte pins. RS01-D05 is `callee-precondition-risk` in rounds 1–5 of `rep-B` and `first-B`, with fixed side `refuted` in every such row. `rep-A` flags rounds 4–5 with fixed side `inconclusive`; `first-A` has no risk rows. Within the producer buckets explicitly used for the scoped false-alarm claim (`both_right` / `false_positive`), independent recomputation finds zero risk rows whose fixed side is not `refuted`.

Two boundaries remain machine-visible. First, the document's parenthetical “354 case-rows per arm per run” does not match the vendored replay rows: `rep-A` and `first-A` contain 355 rows, while `rep-B` and `first-B` contain 354. Second, the 7/71 structural coverage numerator is `not_byte_established` because replay rows contain no applicable-call marker.

This establishes byte and row recomputation only, never implementation correctness, guardrail adequacy, precision, recall, false-alarm-zero outside the explicit row scope, approval, productivity, or outcome quality.
