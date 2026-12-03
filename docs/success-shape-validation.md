# Success extraction shape validation (consumer-pilot#87)

## Decision

The unified runner trusts `scripts/recheck_manifest.json` as registration metadata,
but trust in the channel is not trust in the shape: a malformed `success` field
(truthy string, null, list, int, or missing/non-string `field`, missing/empty/non-list
`values`) previously reached `success.get(...)` inside `run_lane` and crashed the
runner with an `AttributeError` traceback instead of a machine-readable fail-closed
report.

`validate_success_shape` now validates before execution:

- `success` must be an object;
- `success.field` must be a non-empty string;
- `success.values` must be a non-empty list;
- a malformed entry produces registration problems and the lane is **never executed**;
- a valid lane beside a malformed one still executes — malformed registration blocks
  only its own lane, while the registration problem still prevents an overall
  `verified` verdict.

## Judgment points

1. **Validation at registration time, not inside `run_lane`** — the shape is manifest
   metadata, so the failure belongs to registration accounting (visible in
   `registration_problems`), not to the lane verdict vocabulary. A lane that never ran
   is not `not_established` evidence about the lane; it is a registration failure.
2. **No silent partial success** — even when every executable lane verifies, any
   registration problem keeps `overall` away from `verified`.
3. **Optional-lane semantics untouched** — this slice does not redesign aggregation.
4. **Null/empty values fall into the existing missing-or-empty required-key path**
   (they are falsy) — either way the lane never executes; both paths are fail-closed
   and tested.

## Negative tests (tests/test_unified_recheck.py::TestSuccessShapeValidation)

- positive control: valid shape executes and verifies;
- string / null / list / int `success`: rejected, lane never executes;
- missing `field`; non-string `field` (int, list, dict, null); empty-string `field`;
- missing `values`; empty list `values`; non-list `values` (string, dict, int);
- malformed lane never executes even alongside the registration of other lanes;
- no `Traceback`/`AttributeError` ever reaches stderr;
- real manifest end-to-end: 9/9 verified unchanged (pre-existing test).
