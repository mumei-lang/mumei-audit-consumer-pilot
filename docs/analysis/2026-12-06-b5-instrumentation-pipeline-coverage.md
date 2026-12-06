# B5 instrumentation pipeline coverage

This note records the phase-2 consumer-side coverage inventory for B5 instrumentation.

## Result

The consumer-pilot replay pipeline currently emits structured instrumentation events for the `consumer re-check` span through `scripts/replay_iteration2_measurement_stage01.py`. `metrics/b5-instrumentation-coverage/v0.json` covers the complete phase-1 span vocabulary and marks only that consumer-owned span as instrumented.

## Honest limitation

The other spans are producer or pre-consumer stages. Consumer-pilot does not have execution-event bytes for those stages and cannot honestly mark them as instrumented. Their absence is explicit inventory state, not hidden coverage, so full-pipeline coverage remains `not_established` and the readiness element remains `partial`.

Boundary: instrumentation coverage inventory only; no correctness, measurement quality, productivity, approval, or outcome-quality claim.
