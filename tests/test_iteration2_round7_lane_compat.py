import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import copy
import recheck_iteration2_v2_evidence as base
import recheck_iteration2_generation_evidence as gen
import iteration2_producer_compatibility as compat

def minimal_plan(digest_prefix,lane):
 # This is shape-validation input only, not a valid full freeze plan. It is
 # sufficient for lane-key compat behavior and never claims measurement validity.
 return {"schema_version":base.PLAN_SCHEMA,"lane":lane}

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

def test_bundle_schema_accepts_v1():
 assert compat.ITERATION2_V2_BUNDLE_SCHEMA in base.SUPPORTED_BUNDLE_SCHEMAS

def test_bundle_schema_keeps_v0():
 assert base.BUNDLE_SCHEMA in base.SUPPORTED_BUNDLE_SCHEMAS

def test_lane_digest_prefixes_closed():
 assert base.ROUND7_LANE_PLAN_DIGEST_PREFIXES=={"9607b315":"protection","0aab739a":"naturalistic"}
