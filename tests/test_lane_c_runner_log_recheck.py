import json,tempfile
from pathlib import Path
from scripts.validate_lane_c_runner_log_recheck import validate,scan
A=Path('metrics/lane-c-runner-log-recheck/v0.json')
def load():return json.loads(A.read_text())
def mutate(d):
 with tempfile.NamedTemporaryFile('w',suffix='.json') as f:json.dump(d,f);f.flush();return validate(Path('.'),Path(f.name))
def test_committed_recheck_verified():
 r=validate(Path('.'),A);assert r['outcome']=='verified',r['problems'];assert r['summary']['specimen_count']==21;assert r['summary']['completion']['measured']==16;assert r['summary']['completion']['not_measured']==5
def test_exact_retry_matches():
 x=load();assert x['retry_count_verification']['exact_matches']==15;assert x['retry_count_verification']['plus_minimum_rows']==5;assert x['retry_count_verification']['post_success_invocations_total']==0
def test_py01_documented_artifact_difference():
 x=load();row=next(r for r in x['specimens'] if r['specimen']=='py-01-expense-tracker');assert row['table_counted_attempts']==12;assert row['raw_log_invocations']==11;assert row['count_relation']=='documented_invocation_artifact_difference'
def test_not_measured_rows_have_no_success():
 x=load();rows=[r for r in x['specimens'] if r['not_measured']];assert len(rows)==5;assert all(not r['success_attempt_numbers'] for r in rows);assert all(r['not_measured_markers']==1 for r in rows)
def test_scan_problems_empty():
 x,p=scan(Path('.'));assert not p
def test_completion_mutation_fails():
 d=load();d['completion']['measured']=17;assert mutate(d)['outcome']=='not_established'
def test_exact_match_count_mutation_fails():
 d=load();d['retry_count_verification']['exact_matches']=16;assert mutate(d)['outcome']=='not_established'
def test_specimen_count_relation_mutation_fails():
 d=load();d['specimens'][0]['count_relation']='exact_match';assert mutate(d)['outcome']=='not_established'
def test_event_sequence_mutation_fails():
 d=load();d['specimens'][0]['event_sequence']='O';assert mutate(d)['outcome']=='not_established'
def test_boundary_mutation_fails():
 d=load();d['boundary']='quality evidence';assert mutate(d)['outcome']=='not_established'
def test_absolute_path_validates():
 assert validate(Path('.').resolve(),A)['outcome']=='verified'
def test_cli_failure_exit_code():
 import subprocess,tempfile,json as j
 d=load();d['specimen_count']=20
 with tempfile.NamedTemporaryFile('w',suffix='.json') as f:j.dump(d,f);f.flush();r=subprocess.run(['python3','scripts/validate_lane_c_runner_log_recheck.py','.',f.name],capture_output=True)
 assert r.returncode==1
def test_workflow_lane_registered():
 t=Path('.github/workflows/consumer-semantics.yml').read_text();assert 'tests/test_lane_c_runner_log_recheck.py' in t and 'scripts/validate_lane_c_runner_log_recheck.py' in t and 'evidence/lane-c-runner-log-recheck/**' in t

def test_duplicate_table_rows_fail_closed():
 import scripts.validate_lane_c_runner_log_recheck as v
 rows,dups=v.parse_table('| py-01-expense-tracker | 1 | 1 | |\n| py-01-expense-tracker | 2 | final | |\n')
 assert dups==['py-01-expense-tracker'] and rows['py-01-expense-tracker']['counted_attempts']==1

def test_final_success_does_not_assume_attempt_number_across_batches():
 import scripts.validate_lane_c_runner_log_recheck as v
 # Batch-local attempt counters reset to 1; a final-phase first-attempt success
 # is not evidence of selection by itself and must not be rejected mechanically.
 raw=v.parse_status('py-01-expense-tracker fail attempt1 rc=1\npy-01-expense-tracker ok attempt1\n',['py-01-expense-tracker'])
 assert raw['py-01-expense-tracker']['success_attempt_numbers']==[1]
 assert raw['py-01-expense-tracker']['post_success_invocations']==0

def test_first_success_claim_is_partial_not_measurement_wide():
 x=load();claim=x['producer_claim_assessment']['first_success_only_selection_disclosure'];assert claim['fully_established'] is False;assert claim['partially_established'] is True;assert 'predate the log' in claim['reason']
 assert x['selection_effect']['no_post_success_invocations_in_vendored_log'] is True
