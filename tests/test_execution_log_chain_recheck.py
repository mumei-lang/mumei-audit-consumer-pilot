import json,tempfile
from pathlib import Path
from scripts.validate_execution_log_chain_recheck import validate,scan
A=Path('metrics/execution-log-chain-recheck/v0.json')
def load():return json.loads(A.read_text())
def mutate(d):
 with tempfile.NamedTemporaryFile('w',suffix='.json') as f:json.dump(d,f);f.flush();return validate(Path('.'),Path(f.name))
def test_committed_recheck_verified():
 r=validate(Path('.'),A);assert r['outcome']=='verified',r['problems']
def test_event_counts_match_producer_table():
 x=load();assert {k:v['events_total'] for k,v in x['lanes'].items()}=={'round4':176,'round5':161,'round6':161,'round7_naturalistic':306,'round7_protection':151}
def test_rounds4_6_byte_closure_complete():
 x=load()
 for n in (4,5,6):
  lane=x['lanes'][f'round{n}'];b=lane['byte_reverification'];assert b['absent']==0 and b['mismatch']==0 and b['match']==b['pin_backed_match'];assert lane['generation_to_measurement_closure']['complete'] is True
def test_round7_consumer_pin_bytes_available():
 x=load();r=x['producer_claim_assessment']['round7_consumer_pin_byte_availability'];assert r['naturalistic_file_reference_matches']==423;assert r['protection_file_reference_matches']==206;assert r['file_reference_absent_total']==0;assert r['file_reference_mismatch_total']==0;assert r['non_file_digest_marker_total']==2
def test_round7_closure_counts():
 x=load();assert x['lanes']['round7_naturalistic']['generation_to_measurement_closure']['candidate_digests_total']==58;assert x['lanes']['round7_protection']['generation_to_measurement_closure']['candidate_digests_total']==29
def test_llm_request_ids_unrecoverable():
 x=load();assert all(v['unrecoverable_fields']['llm_request_id_fields_present']==0 for v in x['lanes'].values());assert x['producer_claim_assessment']['llm_request_ids'].startswith('never captured')
def test_digest_marker_digest_checked():
 x=load();assert x['lanes']['round7_naturalistic']['byte_reverification']['digest_marker_match']==1;assert all(v['byte_reverification']['digest_marker_mismatch']==0 for v in x['lanes'].values())
def test_source_evidence_pin_checked():
 x=load();assert all(v['source_evidence_pin']=={'checked_files':['freeze_handoff.json','generation_evidence.json','measurement_manifest.json'],'matches':3,'total':3,'complete':True} for v in x['lanes'].values())
def test_scan_clean():assert scan(Path('.'))[1]==[]
def test_closure_mutation_fails():
 d=load();d['lanes']['round4']['generation_to_measurement_closure']['referenced_in_measurement']=27;assert mutate(d)['outcome']=='not_established'
def test_byte_count_mutation_fails():
 d=load();d['lanes']['round7_naturalistic']['byte_reverification']['match']=422;assert mutate(d)['outcome']=='not_established'
def test_assessment_mutation_fails():
 d=load();d['producer_claim_assessment']['round7_consumer_pin_byte_availability']['file_reference_absent_total']=1;assert mutate(d)['outcome']=='not_established'
def test_boundary_mutation_fails():
 d=load();d['producer_claim_assessment']['boundary']='correctness evidence';assert mutate(d)['outcome']=='not_established'
def test_invalid_json_artifact_is_not_established():
 import tempfile
 with tempfile.NamedTemporaryFile('w',suffix='.json') as f:f.write('{bad');f.flush();assert validate(Path('.'),Path(f.name))['outcome']=='not_established'
def test_cli_nonzero_on_mutation():
 import subprocess,json as j
 d=load();d['lanes']['round4']['events_total']=175
 with tempfile.NamedTemporaryFile('w',suffix='.json') as f:j.dump(d,f);f.flush();r=subprocess.run(['python3','scripts/validate_execution_log_chain_recheck.py','.',f.name],capture_output=True)
 assert r.returncode==1
def test_workflow_lane_registered():
 t=Path('.github/workflows/consumer-semantics.yml').read_text();assert 'tests/test_execution_log_chain_recheck.py' in t and 'scripts/validate_execution_log_chain_recheck.py' in t and 'evidence/execution-log-chain-recheck/**' in t
