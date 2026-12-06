import json,tempfile
from pathlib import Path
from scripts.validate_lane_c_llm_remeasurement_recheck import validate
A=Path('metrics/lane-c-llm-remeasurement-recheck/v0.json')
def load():return json.loads(A.read_text())
def mutate(d):
 with tempfile.NamedTemporaryFile('w',suffix='.json') as f:json.dump(d,f);f.flush();return validate(Path('.'),Path(f.name))
def test_committed():
 r=validate(Path('.'),A);assert r['outcome']=='verified',r['problems'];assert r['inventory']['digest_pins']==[17,17];assert r['inventory']['current_symmetric']==[25,117];assert r['inventory']['baseline_symmetric']==[6,117];assert r['inventory']['not_measured']==5;assert r['inventory']['false_alarm_raw']==240
def test_current_detection_mutation_fails():
 d=load();d['detection']['current_symmetric']['detected']=24;assert mutate(d)['outcome']=='not_established'
def test_baseline_detection_mutation_fails():
 d=load();d['detection']['baseline_symmetric']['detected']=7;assert mutate(d)['outcome']=='not_established'
def test_not_measured_mutation_fails():
 d=load();d['measurement_completion']['baseline_not_measured']=d['measurement_completion']['baseline_not_measured'][:-1];assert mutate(d)['outcome']=='not_established'
def test_false_alarm_mutation_fails():
 d=load();d['false_alarms']['current_fixed_raw_unreviewed_conservative']=239;assert mutate(d)['outcome']=='not_established'
def test_completion_inconsistency_mutation_fails():
 d=load();d['analysis_doc']['internal_completion_line_consistent']=True;assert mutate(d)['outcome']=='not_established'
def test_catalog_immutability_mutation_fails():
 d=load();d['measurement_integrity']['planted_catalog_unchanged_since_baseline']=True;assert mutate(d)['outcome']=='not_established'
def test_retry_verifiability_mutation_fails():
 d=load();d['retry_accounting']['independent_verifiability']='verified';assert mutate(d)['outcome']=='not_established'
def test_boundary_mutation_fails():
 d=load();d['boundary']='consumer measurement approval';assert mutate(d)['outcome']=='not_established'
def test_report_preserves_boundary():
 t=Path('docs/analysis/2026-12-06-lane-c-llm-remeasurement-consumer-recheck.md').read_text();assert 'not measurement truth' in t and 'producer-declared' in t
