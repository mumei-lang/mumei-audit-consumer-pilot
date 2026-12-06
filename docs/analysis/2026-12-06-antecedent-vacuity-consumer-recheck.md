# Antecedent-vacuity mutation validation consumer recheck

Date: 2026-12-06
Status: v0.7.4 readiness evidence recheck; no mutation-completeness or correctness verdict.

The consumer vendored the five digest-pinned validation artifacts and the mumei-demo#777 report/patch bytes. All 5/5 artifact SHA-256 and byte-count pins match the producer report. Independent row recomputation confirms the disclosed mechanism boundary: PY04-D10 survives in rounds 3 and 5; SOL03-D02 is structurally not applicable in round 4; PY03-D05 has 2 survivors in round 3 and 1 in round 5; non-false-acceptance surviving cases are GO01-D02, GO01-D03, GO01-D07 and GO02-D03. Total antecedent-vacuity survivors across the vendored artifacts: 24.

This establishes byte/row consistency only. Operator implementation correctness, mutation completeness, semantic equivalence, prompt adequacy, approval, productivity and outcome quality remain outside the evidence boundary.
