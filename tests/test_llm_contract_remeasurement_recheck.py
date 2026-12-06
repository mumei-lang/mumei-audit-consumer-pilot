import json,tempfile
from pathlib import Path
from scripts.validate_llm_contract_remeasurement_recheck import validate
A=Path('metrics/llm-contract-remeasurement-recheck/v0.json')
def load():return json.loads(A.read_text())
def mutate(d):
 with tempfile.NamedTemporaryFile('w',suffix='.json') as f:json.dump(d,f);f.flush();return validate(Path('.'),Path(f.name))
def test_committed():
 r=validate(Path('.'),A);assert r['outcome']=='verified',r['problems'];assert r['inventory']['current_false_acceptance']==[4,4,3];assert r['inventory']['baseline_false_acceptance']==[5,4,4];assert r['inventory']['rs01_d12_current_frequency']==1
def test_current_count_mutation_fails():
 d=load();d['current']['false_acceptance']=[4,4,4];assert mutate(d)['outcome']=='not_established'
def test_baseline_count_mutation_fails():
 d=load();d['baseline']['false_acceptance']=[4,4,4];assert mutate(d)['outcome']=='not_established'
def test_frequency_mutation_fails():
 d=load();d['case_frequency']['RS01-D12']['current']=0;assert mutate(d)['outcome']=='not_established'
def test_crossarm_row_count_mutation_fails():
 d=load();d['cross_arm']['mumei_llm_recorded_rows']=212;assert mutate(d)['outcome']=='not_established'
def test_digest_pin_absence_mutation_fails():
 d=load();d['pin']['digest_pin_in_analysis_doc']=True;assert mutate(d)['outcome']=='not_established'
def test_boundary_mutation_fails():
 d=load();d['boundary']='consumer recheck';assert mutate(d)['outcome']=='not_established'
def test_report_preserves_harness_boundary():
 t=Path('docs/analysis/2026-12-06-llm-contract-remeasurement-consumer-recheck.md').read_text();assert 'not independently executed' in t and 'not measurement truth' in t
