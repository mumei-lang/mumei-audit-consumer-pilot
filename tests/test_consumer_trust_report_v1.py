import json,sys
from pathlib import Path
sys.path.insert(0,'scripts')
from validate_consumer_trust_report_v1 import validate
A=Path('metrics/consumer-trust-report/v1.json')
def load():return json.loads(A.read_text())
def check(d):
 import tempfile
 with tempfile.NamedTemporaryFile('w',suffix='.json') as f:json.dump(d,f);f.flush();return validate(Path('.'),Path(f.name))
def test_committed():
 r=validate(Path('.'),A);assert r['outcome']=='verified',r['problems'];assert r['inventory']['original_links_not_established']==10;assert r['inventory']['resolved_at_posthoc_chain_linkage_level']==5;assert r['inventory']['current_gap_count']==5
def test_resolution_states():
 d=load();states={x['link_class']:x['resolution_state'] for x in d['links_not_established_final_state']};assert states['execution-log causal chain']=='resolved_at_posthoc_chain_linkage_level';assert states['exact-executor replay environment']=='narrowed_but_gap_remains'
def test_gap_flags():
 d=load();assert sum(x['counts_as_current_gap'] for x in d['links_not_established_final_state'])==5;assert all(not x['counts_as_current_gap'] for x in d['links_not_established_final_state'] if x['link_class']=='execution-log causal chain')
def test_residual_boundaries():
 d=load();assert all('llm_request_id' in x['residual_boundary'] for x in d['links_not_established_final_state'] if x['link_class']=='execution-log causal chain');assert all('digest-pinned invocation environment' in x['residual_boundary'] for x in d['links_not_established_final_state'] if x['link_class']=='exact-executor replay environment')
def test_final_state_mutation_fails():
 d=load();x=next(x for x in d['links_not_established_final_state'] if x['link_class']=='execution-log causal chain');x['counts_as_current_gap']=True;assert check(d)['outcome']=='not_established'
def test_inventory_mutation_fails():
 d=load();d['final_state_inventory']['current_gap_count']=0;assert check(d)['outcome']=='not_established'
def test_evidence_pin_mutation_fails():
 d=load();d['final_state_evidence']['execution_log_chain_recheck']['sha256']='0'*64;assert check(d)['outcome']=='not_established'
def test_invalid_json_fails():
 p=Path('/tmp/trustv1bad.json');p.write_text('{');assert validate(Path('.'),p)['outcome']=='not_established'
def test_lane_registered():
 t=Path('.github/workflows/consumer-semantics.yml').read_text();assert 'test_consumer_trust_report_v1.py' in t and 'scripts/validate_consumer_trust_report_v1.py' in t and 'metrics/consumer-trust-report/v1.json' in t
def test_boundary():
 d=load();assert 'not original capture' in d['boundary'] and 'never correctness' in d['boundary']
