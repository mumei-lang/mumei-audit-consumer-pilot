# Round-4 consumer readiness: policy/guidance digest sensitivity

Date: 2026-12-05
Status: pre-round-4 readiness analysis

## Question

Round-4 will use revised R1 guidance. If the guidance text changes, the producer-side policy bytes and therefore the policy-document sha256 may change. This note checks whether consumer verifiers hardcode the round-3 policy digest or otherwise expect round-3 policy bytes as the permanent reference value.

## Finding

No code change is required before round-4 for policy-digest handling.

The round-3 policy digest `56174328fde378a0d475eaf234435c03f5672a92d60a15a9264275f1631abc9d` does not appear in validator code or workflow code. It appears only as data in pinned round-3 evidence. Consumer validators compare policy digests within the bundle being validated:

1. `plan.candidate_generation.policy_document.{reference,sha256}` must be well-formed;
2. the referenced policy bytes must be present in the same bundle;
3. the sha256 of those bytes must equal the frozen-plan pin;
4. `generation_evidence.policy_document` bytes must recompute to their own declared digest and be byte-identical to the frozen-plan policy bytes;
5. candidate `policy_id` values must match the policy document's `policy_id` where applicable.

These are intra-bundle consistency checks. They do not compare a round-4 policy digest against a hardcoded round-3 digest.

## Round-4 operational requirements

The verifier still correctly requires explicit consumer compatibility admission for a new producer revision. Round-4 therefore needs a reviewed update to `scripts/iteration2_producer_compatibility.py` for the new producer commit before the real bundle is accepted. That admission is revision governance, not a policy-digest hardcode.

Round-4 re-verification should check:

- the new `policy.json` bytes are the bytes pinned by the frozen plan;
- the new prompt/template/guidance digest fields inside the policy are internally well-formed;
- generation evidence uses the same policy bytes as the frozen plan;
- no consumer result treats digest equality with round-3 policy bytes as a requirement;
- any deliberate policy-id change is consistently propagated through policy, plan, and candidates.

## Residual limitation

This analysis establishes the absence of round-3 policy-digest hardcoding in current consumer validation code. It does not establish that revised guidance is correct, adequate, approved, semantically equivalent, or effective. It also does not pre-accept the round-4 producer revision; that remains a separate explicit compatibility decision.
