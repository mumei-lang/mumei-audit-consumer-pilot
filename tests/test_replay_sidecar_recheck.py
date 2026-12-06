import json,tempfile
from pathlib import Path
from scripts.validate_replay_sidecar_recheck import validate,scan
A=Path('metrics/replay-sidecar-recheck/v0.json')
def L():return json.loads(A.read_text())
def M(d):
 with tempfile.NamedTemporaryFile('w',suffix='.json') as f:json.dump(d,f);f.flush();return validate(Path('.'),Path(f.name))
def test_verified():r=validate(Path('.'),A);assert r['outcome']=='verified',r['problems']
def test_counts():x=L();assert [(x['rounds'][f'round{n}']['port_count'],x['rounds'][f'round{n}']['report_row_count']) for n in (4,5,6)]==[(41,34),(41,31),(75,31)]
def test_replay_counts_independently_verifiable():x=L();assert x['producer_claim_assessment']['reconstruction_reports_committed'] is True;assert x['producer_claim_assessment']['replay_outcome_counts_independently_verifiable'] is True;assert x['producer_claim_assessment']['producer_escalation_required'] is False
def test_replay_summary_counts():
 x=L();assert [(x['rounds'][f'round{n}']['reconstruction_report']['status_counts']['reproduced'],x['rounds'][f'round{n}']['reconstruction_report']['status_counts']['diverged']) for n in (4,5,6)]==[(31,3),(28,3),(25,6)]
def test_manifest_and_report_pins():
 x=L()
 for n in (4,5,6):
  r=x['rounds'][f'round{n}']['reconstruction_report'];assert r['manifest_pin_matches'] and r['manifest_path_matches'] and r['round_matches'] and r['z3_report_pin_matches'] and r['executor_report_pin_matches']
def test_measurement_report_files_pin_backed():
 x=L();assert all(x['rounds'][f'round{n}']['measurement_report_pin']['complete'] for n in (4,5,6));assert [x['rounds'][f'round{n}']['measurement_report_pin']['matches'] for n in (4,5,6)]==[4,4,2]
def test_frozen_plan_and_ports_match_sidecar():
 x=L()
 for n in (4,5,6):
  r=x['rounds'][f'round{n}']['reconstruction_report'];assert r['frozen_plan_digest_matches'] and r['port_rows_match_sidecar'] and r['port_pin_checks_complete'] and r['port_summary_matches'];assert r['port_pin_mismatch_keys']==[]
def test_replay_row_status_derived_from_variants():
 x=L();assert all(x['rounds'][f'round{n}']['reconstruction_report']['row_statuses_match_variant_verdicts'] for n in (4,5,6));assert all(x['rounds'][f'round{n}']['reconstruction_report']['row_status_mismatch_keys']==[] for n in (4,5,6))
def test_manifest_consistency_detail():
 x=L()
 for n in (4,5,6):
  r=x['rounds'][f'round{n}']['reconstruction_report'];assert r['manifest_summary_matches'] and r['manifest_closure_matches'] and r['closure_detail_matches'] and r['schema_exact']
def test_expected_rows_match_measurement_bytes():x=L();assert all(x['rounds'][f'round{n}']['reconstruction_report']['expected_rows_match_measurement_bytes'] for n in (4,5,6));assert all(x['rounds'][f'round{n}']['reconstruction_report']['expected_mismatch_keys']==[] for n in (4,5,6))
def test_coverage_matches():x=L();assert all(x['rounds'][f'round{n}']['reconstruction_report']['coverage_matches_independent_rows'] for n in (4,5,6))
def test_ts01_correction_supported():x=L();a=x['producer_claim_assessment'];assert a['ts01_d07_run2_false_acceptance_claim_supported'] is False;assert a['ts01_d07_run2_correction_supported'] is True;assert a['ts01_d07_run2_consumer_observation']['buggy_outcome']=='inconclusive'
def test_ts01_round6_replay_shape():
 x=L();r=x['rounds']['round6']['ts01_d07_run2_correction'];assert r['present_in_diverged'] and r['expected_inconclusive_pair'] and r['replay_definite_refinement'] and not r['false_acceptance_shape_supported']
def test_ts03_shape_supported():x=L();assert x['producer_claim_assessment']['ts03_d09_false_acceptance_labels_supported'] is True;assert x['producer_claim_assessment']['ts03_d09_false_acceptance_not_reproduced_shape_supported'] is True
def test_ts03_counts():x=L();assert [x['rounds'][f'round{n}']['ts03_d09_replay_characterization']['diverged_count'] for n in (4,5,6)]==[3,3,5]
def test_scan_clean():assert scan(Path('.'))[1]==[]
def test_summary_mutation_fails():d=L();d['rounds']['round4']['reconstruction_report']['status_counts']['reproduced']=30;assert M(d)['outcome']=='not_established'
def test_assessment_mutation_fails():d=L();d['producer_claim_assessment']['producer_escalation_required']=True;assert M(d)['outcome']=='not_established'
def test_ts01_mutation_fails():d=L();d['rounds']['round6']['ts01_d07_run2_correction']['expected_inconclusive_pair']=False;assert M(d)['outcome']=='not_established'
def test_boundary_mutation_fails():d=L();d['producer_claim_assessment']['boundary']='correctness evidence';assert M(d)['outcome']=='not_established'
def test_workflow():t=Path('.github/workflows/consumer-semantics.yml').read_text();assert 'tests/test_replay_sidecar_recheck.py' in t and 'scripts/validate_replay_sidecar_recheck.py' in t and 'evidence/replay-sidecar-recheck/**' in t
def test_report_keys_unique_and_z3_all_pins():
 x=L();assert all(x['rounds'][f'round{n}']['report_row_keys_unique'] is True for n in (4,5,6));assert all(x['rounds'][f'round{n}']['z3_pin_matches'] is True for n in (4,5,6))
def test_cli_exception_not_crash_shape():
 import subprocess,tempfile,json as j
 d=L()
 with tempfile.NamedTemporaryFile('w',suffix='.json') as f:j.dump(d,f);f.flush();r=subprocess.run(['python3','scripts/validate_replay_sidecar_recheck.py','/definitely/missing',f.name],capture_output=True)
 assert r.returncode==1 and b'not_established' in r.stdout
def test_invalid_json_not_established():
 with tempfile.NamedTemporaryFile('w',suffix='.json') as f:f.write('{bad');f.flush();assert validate(Path('.'),Path(f.name))['outcome']=='not_established'
