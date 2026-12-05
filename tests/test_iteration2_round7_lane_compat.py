import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import recheck_iteration2_v2_evidence as base
import recheck_iteration2_generation_evidence as gen
import iteration2_producer_compatibility as compat

def valid_policy(**kw):
 p={"schema_version":gen.POLICY_SCHEMA,"policy_id":"iteration2-generation-policy-v0-uniform-blind","inputs_allowlist":list(gen.REQUIRED_ALLOW),"forbidden_inputs":list(gen.REQUIRED_FORBIDDEN),"uniform_blind_declaration":gen.POLICY_UNIFORM_BLIND_DECLARATION,"cohort_independence_declaration":gen.POLICY_COHORT_INDEPENDENCE_DECLARATION,"llm_identity":{"provider":"openrouter","model":"openai/gpt-6-luna","prompt_template_sha256":"a"*64,"decode_parameters":{"seed":0,"temperature":0}},"output_artifact_rule":{"artifact_format":"mumei-demo.iteration2-candidate/v1","digest_algorithm":"sha256","per_row_artifacts":True},"candidate_artifact_format":"mumei-demo.iteration2-candidate/v1","llm_output_boundary":"live LLM output is untrusted draft bytes: model identity, prompt digests, and decode parameters pin what was declared, never the quality, honesty, or correctness of the output"}
 p.update(kw);return p

def test_round7_producer_revision_registered():
 e=compat.PRODUCER_REVISION_COMPATIBILITY[compat.ROUND7_LANE_THREADING_PRODUCER_REFERENCE_COMMIT]
 assert e["lane_aware_round7"] is True and e["generation_refusal_accounting"] is True

def test_round6_revision_not_lane_aware():
 assert compat.PRODUCER_REVISION_COMPATIBILITY[compat.ROUND6_CORPUS75_PRODUCER_REFERENCE_COMMIT]["lane_aware_round7"] is False

def test_policy_guidance_variant_rejected_legacy():
 problems=[];gen.validate_policy(valid_policy(guidance_variant="protection"),problems)
 assert any("exact keys violation" in x or "unexpected outside round-7" in x for x in problems)

def test_policy_guidance_variant_accepted_round7():
 problems=[];gen.validate_policy(valid_policy(guidance_variant="protection"),problems,lane_aware_round7=True)
 assert not any("guidance_variant" in x for x in problems),problems

def test_policy_guidance_variant_closed_set():
 problems=[];gen.validate_policy(valid_policy(guidance_variant="hybrid"),problems,lane_aware_round7=True)
 assert any("must be exactly" in x for x in problems)

def test_policy_guidance_variant_must_match_plan_lane():
 problems=[];gen.validate_policy(valid_policy(guidance_variant="naturalistic"),problems,lane_aware_round7=True,expected_guidance_variant="protection")
 assert any("does not match frozen plan lane" in x for x in problems)

def test_policy_guidance_variant_matches_plan_lane():
 problems=[];gen.validate_policy(valid_policy(guidance_variant="protection"),problems,lane_aware_round7=True,expected_guidance_variant="protection")
 assert not any("guidance_variant" in x for x in problems),problems

def test_bundle_schema_accepts_v1():
 assert compat.ITERATION2_V2_BUNDLE_SCHEMA in base.SUPPORTED_BUNDLE_SCHEMAS

def test_bundle_schema_keeps_v0():
 assert base.BUNDLE_SCHEMA in base.SUPPORTED_BUNDLE_SCHEMAS

def test_lane_digests_closed():
 assert base.ROUND7_LANE_PLAN_DIGESTS=={"9607b3150b03a51f6f06fa3ab3a626416bd1f4a7fe7c8fae27be250a9f4a4de3":"protection","0aab739a8e56f20e65fb3f0c0bbc36a2f1f8d6449ea633126d9fd21ec7db7965":"naturalistic"}

def test_report_lane_accepted_for_exact_round7_digest():
 protection_digest=next(d for d,l in base.ROUND7_LANE_PLAN_DIGESTS.items() if l=="protection")
 report={"schema_version":base.REPORT_SCHEMA,"evaluation_plan_digest":protection_digest,"lane":"protection"}
 problems=[];base.validate_report_shape(report,problems,refusal_aware=True)
 assert not any("report.lane" in x or ("report: shape mismatch" in x and "lane" in x) for x in problems),problems

def test_report_lane_wrong_value_rejected():
 digest,expected=next(iter(base.ROUND7_LANE_PLAN_DIGESTS.items()))
 wrong="naturalistic" if expected=="protection" else "protection"
 report={"schema_version":base.REPORT_SCHEMA,"evaluation_plan_digest":digest,"lane":wrong}
 problems=[];base.validate_report_shape(report,problems,refusal_aware=True)
 assert any("report.lane: does not match" in x for x in problems)

def test_report_lane_rejected_outside_round7_digest():
 report={"schema_version":base.REPORT_SCHEMA,"evaluation_plan_digest":"0"*64,"lane":"protection"}
 problems=[];base.validate_report_shape(report,problems,refusal_aware=True)
 assert any("lane key accepted only" in x or "shape mismatch" in x for x in problems)

def test_round7_baseline_reference_shape_is_content_digest():
 assert base.ROUND7_BASELINE_BINDING_REFERENCE_PREFIX=="round7-freeze-input-sha256:"
