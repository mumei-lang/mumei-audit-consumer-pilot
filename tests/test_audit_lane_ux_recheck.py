import json,tempfile
from pathlib import Path
from scripts.validate_audit_lane_ux_recheck import validate,scan
A=Path('metrics/audit-lane-ux-recheck/v0.json')
def load():return json.loads(A.read_text())
def mut(d):
 with tempfile.NamedTemporaryFile('w',suffix='.json') as f:json.dump(d,f);f.flush();return validate(Path('.'),Path(f.name))
def test_committed_verified():
 r=validate(Path('.'),A);assert r['outcome']=='verified',r['problems'];assert r['summary']['capture_files_pinned']==20
def test_lane_separation_values():
 x=load();assert x['lanes']['deterministic']['json_tier_counts']['verified_defect_evidence']==1;assert x['lanes']['llm']['json_tier_counts']['llm_hypothesis']==1;assert x['lanes']['llm']['json_tier_counts']['verified_defect_evidence']==0
def test_ux_gap_values():
 x=load();assert x['ux_gap']=={'human_outputs_byte_identical':True,'default_human_omits_evidence_tier':True,'legacy_report_tier_lines_distinct':True,'severity_not_provenance':True}
def test_sdk_values():
 x=load();assert x['lanes']['deterministic']['sdk_call_count']==0;assert x['lanes']['llm']['sdk_call_count']==2;assert x['lanes']['llm']['sdk_calls_all_returned_temperature_zero'] is True
def test_scan_clean():assert scan(Path('.'))[1]==[]
def test_tier_mutation_fails():
 d=load();d['lanes']['llm']['json_tier_counts']['verified_defect_evidence']=1;assert mut(d)['outcome']=='not_established'
def test_gate_mutation_fails():
 d=load();d['lanes']['llm']['gate_exit_codes']['refuted']=1;assert mut(d)['outcome']=='not_established'
def test_ux_mutation_fails():
 d=load();d['ux_gap']['human_outputs_byte_identical']=False;assert mut(d)['outcome']=='not_established'
def test_boundary_mutation_fails():
 d=load();d['evidence_boundary']='proof';assert mut(d)['outcome']=='not_established'
def test_cli_nonzero():
 import subprocess,json as j
 d=load();d['capture_files_pinned']=19
 with tempfile.NamedTemporaryFile('w',suffix='.json') as f:j.dump(d,f);f.flush();r=subprocess.run(['python3','scripts/validate_audit_lane_ux_recheck.py','.',f.name],capture_output=True)
 assert r.returncode==1
def test_workflow_registered():
 t=Path('.github/workflows/consumer-semantics.yml').read_text();assert 'tests/test_audit_lane_ux_recheck.py' in t and 'scripts/validate_audit_lane_ux_recheck.py' in t and 'evidence/audit-lane-ux-recheck/**' in t

def test_sarif_evidence_files_tracked():
 import subprocess
 tracked=subprocess.check_output(['git','ls-files','evidence/audit-lane-ux-recheck/capture'],text=True)
 assert 'deterministic/audit.sarif' in tracked and 'llm/audit.sarif' in tracked

def test_strict_record_shapes():
 x=load();assert x['observation_checks']['audit_exit_matches_refuted_gate'] is True;assert all(x['lanes'][z]['validation_status']=='validated' for z in ('deterministic','llm'))
def test_validation_status_mutation_fails():
 d=load();d['lanes']['llm']['validation_status']='invalid';assert mut(d)['outcome']=='not_established'
def test_capture_attributes_protect_bytes():
 assert Path('evidence/audit-lane-ux-recheck/capture/.gitattributes').read_text()=='* binary\n'
