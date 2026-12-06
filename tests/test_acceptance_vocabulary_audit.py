import json,tempfile
from pathlib import Path
from scripts.validate_acceptance_vocabulary_audit import validate
A=Path('metrics/acceptance-vocabulary-audit/v0.json')
def load():return json.loads(A.read_text())
def mutate(d):
 with tempfile.NamedTemporaryFile('w',suffix='.json') as f:json.dump(d,f);f.flush();return validate(Path('.'),Path(f.name))
def test_committed_audit_verified():
 r=validate(Path('.'),A);assert r['outcome']=='verified',r['problems'];assert r['inventory']['acceptance_canonical']==86;assert r['inventory']['legacy_domain_outcome']==3;assert r['inventory']['unclassified_outcome']==0;assert r['inventory']['acceptance_alias']==0
def test_canonical_count_mutation_fails():
 d=load();d['counts']['acceptance_canonical']=85;assert mutate(d)['outcome']=='not_established'
def test_alias_count_mutation_fails():
 d=load();d['counts']['acceptance_alias']=1;assert mutate(d)['outcome']=='not_established'
def test_unclassified_count_mutation_fails():
 d=load();d['counts']['unclassified_outcome']=1;assert mutate(d)['outcome']=='not_established'
def test_legacy_domain_count_mutation_fails():
 d=load();d['counts']['legacy_domain_outcome']=2;assert mutate(d)['outcome']=='not_established'
def test_payload_entries_mutation_fails():
 d=load();d['counts']['payload_or_process_entries']=123;assert mutate(d)['outcome']=='not_established'
def test_row_digest_mutation_fails():
 d=load();d['rows'][0]['sha256']='0'*64;assert mutate(d)['outcome']=='not_established'
def test_external_surface_status_mutation_fails():
 d=load();d['external_surfaces']['release artifact']['status']='verified';assert mutate(d)['outcome']=='not_established'
def test_boundary_mutation_fails():
 d=load();d['boundary']='acceptance approval evidence';assert mutate(d)['outcome']=='not_established'
def test_boolean_count_mutation_fails():
 d=load();d['counts']['acceptance_alias']=False;assert mutate(d)['outcome']=='not_established'
def test_absolute_repo_path_validates():
 assert validate(Path('.').resolve(),A)['outcome']=='verified'
def test_cli_failure_exit_code():
 import subprocess,tempfile,json as j
 d=load();d['counts']['acceptance_canonical']=0
 with tempfile.NamedTemporaryFile('w',suffix='.json') as f:j.dump(d,f);f.flush();r=subprocess.run(['python3','scripts/validate_acceptance_vocabulary_audit.py','.',f.name],capture_output=True)
 assert r.returncode==1
def test_workflow_trigger_covers_audit_inputs():
 t=Path('.github/workflows/consumer-semantics.yml').read_text();assert 'scripts/validate_acceptance_vocabulary_audit.py' in t and 'profiles/acceptance-vocabulary-taxonomy/**' in t and 'metrics/acceptance-vocabulary-audit/**' in t

def test_report_preserves_scope_boundary():
 t=Path('docs/analysis/2026-12-06-acceptance-vocabulary-consumer-audit.md').read_text();assert 'payload/process statuses are not acceptance verdicts' in t and 'not semantic equivalence' in t
