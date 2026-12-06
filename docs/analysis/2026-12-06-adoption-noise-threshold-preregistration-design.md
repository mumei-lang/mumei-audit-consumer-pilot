# Adoption-noise threshold pre-registration design

Status: design only. No threshold is implemented or enabled by this document.

## Purpose

If adoption-noise metrics ever receive thresholds, the thresholds must be fixed before evaluation use. Post-hoc threshold selection would make longitudinal noise evidence unfalsifiable. This design defines a pre-registration mechanism for a later implementation phase.

## Non-goals

- No pass/fail release gate in v0.7.4 readiness.
- No claim that noise rate is correctness, adoption success, productivity, lane reliability, or outcome quality.
- No threshold tuning against the same observations being evaluated.

## Proposed artifact

`profiles/adoption-noise-threshold-preregistration/v0.json` should contain exact keys:

- `schema`
- `created_before_evaluation_use` — boolean constant `true`
- `metric_thresholds` — list of objects with exact keys `metric`, `lane`, `threshold`, `direction`, `window`, `baseline_source`, `rationale_digest`, `boundary`
- `baseline_distribution` — digest-pinned reference to the frozen metrics artifact(s) used to derive variation, never live-moving data
- `evaluation_exclusion` — explicit statement that observations used to derive the baseline are excluded from threshold pass/fail evaluation
- `modification_policy` — any threshold change requires a new versioned artifact and never edits the historical artifact
- `boundary`

## Threshold derivation rule

For each metric and lane, compute a baseline distribution only from frozen pre-registered observations. The candidate threshold may use a transparent robust variation summary, such as median absolute deviation or an empirical quantile, but the exact estimator, inclusion window, direction, and rounding rule must be recorded before evaluation. The design does not choose those numerical values here because doing so without a frozen evaluation split would invite post-hoc fitting.

## Anti-post-hoc controls

1. The artifact is immutable once used for evaluation.
2. The validator recomputes baseline source digests and rejects missing or ambiguous provenance.
3. The evaluation implementation must record the pre-registration artifact digest before reading the evaluation-window observations.
4. Baseline observations and evaluation observations must be disjoint by explicit round/execution identifiers.
5. A changed threshold is a new preregistration version, never a reinterpretation of old evidence.
6. Missing evidence stays `not_established`; it is never treated as pass or fail.

## Implementation boundary

The later validator should verify structure and disjointness only. It must not infer threshold adequacy, defect presence, correctness, specification quality, adoption success, semantic equivalence, productivity, or outcome quality.
