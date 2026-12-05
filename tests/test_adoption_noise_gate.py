from scripts.validate_adoption_noise_gate import validate

def doc():
 return {"schema":"mumei-audit-consumer-pilot.adoption-noise-gate-input/v0","subject_id":"s","hard_failures":[],"environment":{"pinned_inputs_closed":True,"pinned_runtime_closed":True,"negative_control_available":True,"mismatch_environment_only":False},"normalization":{"audited":True,"residual_classes":[]},"population":{"lineage_joined":True,"refusal_accounting_version_match":True,"witness_schema_version_match":True,"cohort_preserving":True},"actor_partition":{"independent_human_partition_required":False,"independent_human_partition_present":False},"artifact_freshness":True}

def test_valid_established(): assert validate(doc())["decision"]=="established"
def test_hard_failure_blocks(): d=doc(); d["hard_failures"]=["digest mismatch"]; assert validate(d)["decision"]=="not_established"
def test_human_partition_not_measurable(): d=doc(); d["actor_partition"]={"independent_human_partition_required":True,"independent_human_partition_present":False}; assert validate(d)["decision"]=="not-measurable"
def test_stale_artifact_blocks(): d=doc(); d["artifact_freshness"]=False; assert validate(d)["decision"]=="not_established"
def test_unpinned_runtime_blocks(): d=doc(); d["environment"]["pinned_runtime_closed"]=False; assert validate(d)["decision"]=="not_established"
def test_environment_mismatch_needs_control(): d=doc(); d["environment"]["mismatch_environment_only"]=True; d["environment"]["negative_control_available"]=False; assert validate(d)["decision"]=="not_established"
def test_semantic_difference_not_noise(): d=doc(); d["normalization"]["residual_classes"]=["semantic-outcome-difference"]; assert validate(d)["decision"]=="not_established"
def test_population_gate_blocks(): d=doc(); d["population"]["cohort_preserving"]=False; assert validate(d)["decision"]=="not_established"
def test_exact_keys_fail_closed(): d=doc(); d["extra"]=1; assert validate(d)["decision"]=="not_established"
