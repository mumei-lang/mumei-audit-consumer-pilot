import json
from pathlib import Path
from scripts.validate_benchmark_baseline_precheck import validate
A=Path('metrics/benchmark-baseline-precheck/v0.json')
def load():return json.loads(A.read_text())
def mutate(d):
 import tempfile
 with tempfile.NamedTemporaryFile('w',suffix='.json') as f:json.dump(d,f);f.flush();return validate(Path('.'),Path(f.name))
def test_committed():
 r=validate(Path('.'),A);assert r['outcome']=='verified',r['problems'];assert r['inventory']['lane_c_detected']==12;assert r['inventory']['lane_c_false_alarms']==211
def test_schema_mutation_fails():
 d=load();d['schema']='wrong';assert mutate(d)['outcome']=='not_established'
def test_lane_detected_mutation_fails():
 d=load();d['lane_c_llm']['detected']=13;assert mutate(d)['outcome']=='not_established'
def test_alarm_count_mutation_fails():
 d=load();d['lane_c_llm']['fixed_false_alarms']=210;assert mutate(d)['outcome']=='not_established'
def test_contract_mean_mutation_fails():
 d=load();d['contract_benchmark']['false_acceptance_mean_per_71']=4.0;assert mutate(d)['outcome']=='not_established'
def test_contract_run_vector_mutation_fails():
 d=load();d['contract_benchmark']['false_acceptance_runs']=[4,4,4];assert mutate(d)['outcome']=='not_established'
def test_planted_defect_overclaim_fails():
 d=load();d['planted_defect_precheck']['status']='verified';assert mutate(d)['outcome']=='not_established'
def test_exact_keys_mutation_fails():
 d=load();d['extra']=1;assert mutate(d)['outcome']=='not_established'
def test_boundary_mutation_fails():
 d=load();d['boundary']='baseline only';assert mutate(d)['outcome']=='not_established'
def test_runbook_exists_and_preserves_not_established_gate():
 t=Path('docs/analysis/2026-12-06-benchmark-remeasurement-consumer-recheck-runbook.md').read_text();assert 'not_established' in t and 'synthetic fixtures' in t and '4.33/71' in t and '12/171' in t
