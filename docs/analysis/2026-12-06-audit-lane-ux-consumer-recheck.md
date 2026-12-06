# Audit-lane UX consumer re-check

Date: 2026-12-06
Role: independent consumer consistency re-check of mumei-demo #760.

Machine artifact: `metrics/audit-lane-ux-recheck/v0.json` (sha256 `49b192dc39a35a7de031412cac706fb176072c1016c7e2775ef664d1aaeae080`, 3089 bytes; pin index sha256 `4099b71b5f5aac380415953b44b546d024cf541a3baa8cfea12b6c7e6a6c1533`, 4082 bytes). Producer commit: `d500c470f5d0e04732b1cbc00726808a7c916a53`.

## Results

All 20 producer-pinned capture files matched SHA-256, byte count, and independently recomputed Git blob SHA. JSON finding summaries reconcile with finding rows. The deterministic lane has 1 `verified_defect_evidence` and 0 `llm_hypothesis`; the LLM lane has 1 `llm_hypothesis` and 0 `verified_defect_evidence`. SARIF has one `error` row in each lane, with tier carried only in `mumei:evidence_tier`. Gate exits match the producer table (`refuted`/`high-confidence`/`never`: deterministic 1/1/0, LLM 0/0/0). Both validator runs report zero problems. The deterministic lane records zero SDK calls; the LLM lane records two returned SDK calls with numeric temperature 0.

The default human outputs are byte-identical and omit the evidence tier, while embedded legacy report tier lines differ. This confirms the documented human-UX separation gap as an output-structure observation.

## Boundary

This validates byte integrity and internal consistency of published captures. Network behavior is producer-recorded harness evidence, not independent live proof. It does not establish defect truth, implementation correctness, adequacy, approval, operational success, semantic equivalence, or outcome quality. Mixed verified-plus-hypothesis rows, operational exit 2, and GitHub code-scanning presentation remain unreached.

Unreached: live provider behavior, mixed-tier single-run coexistence, operational error exit 2, code-scanning UI.
