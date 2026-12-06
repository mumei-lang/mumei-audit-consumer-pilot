# Consumer validator mutation matrix

The stage0–5 mutation-coverage inventory is machine-pinned in `metrics/validator-mutation-matrix/v0.json`. Existing validator surfaces stage0, stage1, stage2, stage3, and stage5 are marked covered only when their mutation-oriented test files and representative fail-closed tests are present. Stage4 is `not_applicable_no_stage4_validator` because the iteration2 consumer replay suite has no stage4 validator surface; this is structural absence, not hidden coverage.

Mutation-test presence is machinery coverage only. It is not detection completeness, correctness, adequacy, approval, measurement truth, semantic equivalence, or outcome-quality evidence.
