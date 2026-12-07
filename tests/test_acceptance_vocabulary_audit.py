import json,tempfile
from pathlib import Path
from scripts.validate_acceptance_vocabulary_audit import validate,demo_evidence_pack_surface
A=Path('metrics/acceptance-vocabulary-audit/v0.json')
def load():return json.loads(A.read_text())
def mutate(d):
 with tempfile.NamedTemporaryFile('w',suffix='.json') as f:json.dump(d,f);f.flush();return validate(Path('.'),Path(f.name))
def test_committed_audit_verified():
 r=validate(Path('.'),A);assert r['outcome']=='verified',r['problems'];assert r['inventory']['acceptance_canonical']==90;assert r['inventory']['legacy_domain_outcome']==3;assert r['inventory']['unclassified_outcome']==0;assert r['inventory']['acceptance_alias']==0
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
 t=Path('.github/workflows/consumer-semantics.yml').read_text();assert 'scripts/validate_acceptance_vocabulary_audit.py' in t and 'profiles/acceptance-vocabulary-taxonomy/**' in t and 'metrics/acceptance-vocabulary-audit/**' in t and 'evidence/demo-evidence-pack/v0/pack/**' in t and 'evidence/**/*.sarif' in t and 'evidence/release-artifact-v0.7.3/extracted-json/**' in t

def demo_surface():return load()['external_surfaces']['mumei-demo evidence pack']
def test_demo_evidence_pack_surface_established():
 s=demo_surface();assert s['status']=='established';assert s['files_pinned']==23;assert s['json_files_scanned']==14;assert s['root_acceptance_outcome_counts']['unclassified_outcome']==0;assert sum(s['root_acceptance_outcome_counts'].values())==0
def test_demo_evidence_pack_payload_tokens_are_not_acceptance():
 s=demo_surface();t=s['payload_or_process_token_counts'];assert t['verified']==3 and t['refuted']==3 and t['success']==2 and t['accepted']==1;assert all(x['family'] in {'process_status','producer_or_domain_payload'} for x in s['payload_or_process_recursive_entries']);assert any(x['key']=='verification_status' and x['key_scope']=='domain_payload_key' for x in s['payload_or_process_recursive_entries'])
def test_demo_surface_status_mutation_fails():
 d=load();d['external_surfaces']['mumei-demo evidence pack']['status']='not_established';assert mutate(d)['outcome']=='not_established'
def test_demo_surface_payload_mutation_fails():
 d=load();d['external_surfaces']['mumei-demo evidence pack']['payload_or_process_token_counts']['verified']=2;assert mutate(d)['outcome']=='not_established'
def test_demo_surface_pin_digest_mutation_fails():
 d=load();d['external_surfaces']['mumei-demo evidence pack']['pin_sha256']='0'*64;assert mutate(d)['outcome']=='not_established'
def test_demo_pack_pin_detects_byte_mismatch(tmp_path):
 import shutil
 src=Path('evidence/demo-evidence-pack/v0');dst=tmp_path/'evidence/demo-evidence-pack/v0';shutil.copytree(src,dst)
 f=dst/'pack/audit.json';f.write_bytes(f.read_bytes()+b' ')
 profile=json.loads(Path('profiles/acceptance-vocabulary-taxonomy/v0.json').read_text());s,problems=demo_evidence_pack_surface(tmp_path,profile);assert s['status']=='not_established';assert any('sha256 mismatch audit.json' in x for x in problems)
def test_demo_pack_pin_detects_unpinned_file(tmp_path):
 import shutil
 src=Path('evidence/demo-evidence-pack/v0');dst=tmp_path/'evidence/demo-evidence-pack/v0';shutil.copytree(src,dst);(dst/'pack/extra.json').write_text('{}')
 profile=json.loads(Path('profiles/acceptance-vocabulary-taxonomy/v0.json').read_text());s,problems=demo_evidence_pack_surface(tmp_path,profile);assert s['status']=='not_established';assert any('unpinned vendored file extra.json' in x for x in problems)
def test_demo_pack_pin_detects_missing_file(tmp_path):
 import shutil
 src=Path('evidence/demo-evidence-pack/v0');dst=tmp_path/'evidence/demo-evidence-pack/v0';shutil.copytree(src,dst);(dst/'pack/manifest.json').unlink()
 profile=json.loads(Path('profiles/acceptance-vocabulary-taxonomy/v0.json').read_text());s,problems=demo_evidence_pack_surface(tmp_path,profile);assert s['status']=='not_established';assert any('missing vendored file manifest.json' in x for x in problems)

def test_demo_pin_requires_generation_commits(tmp_path):
 import shutil
 src=Path('evidence/demo-evidence-pack/v0');dst=tmp_path/'evidence/demo-evidence-pack/v0';shutil.copytree(src,dst);pin=json.loads((dst/'PINNED_SOURCE.json').read_text());del pin['generation'];(dst/'PINNED_SOURCE.json').write_text(json.dumps(pin))
 profile=json.loads(Path('profiles/acceptance-vocabulary-taxonomy/v0.json').read_text());s,problems=demo_evidence_pack_surface(tmp_path,profile);assert s['status']=='not_established';assert any('generation commit pins' in x for x in problems)
def test_demo_pin_rejects_duplicate_file_rows(tmp_path):
 import shutil
 src=Path('evidence/demo-evidence-pack/v0');dst=tmp_path/'evidence/demo-evidence-pack/v0';shutil.copytree(src,dst);pin=json.loads((dst/'PINNED_SOURCE.json').read_text());pin['files'].append(dict(pin['files'][0]));(dst/'PINNED_SOURCE.json').write_text(json.dumps(pin))
 profile=json.loads(Path('profiles/acceptance-vocabulary-taxonomy/v0.json').read_text());s,problems=demo_evidence_pack_surface(tmp_path,profile);assert s['status']=='not_established';assert any('duplicate file row' in x for x in problems)

def test_all_pinned_pack_files_are_tracked():
 import subprocess
 pin=json.loads(Path('evidence/demo-evidence-pack/v0/PINNED_SOURCE.json').read_text());tracked=set(subprocess.check_output(['git','ls-files','evidence/demo-evidence-pack/v0/pack'],text=True).splitlines());missing=[row['path'] for row in pin['files'] if 'evidence/demo-evidence-pack/v0/pack/'+row['path'] not in tracked];assert not missing,missing

def release_surface():return load()['external_surfaces']['release artifact']
def test_release_artifact_surface_established():
 s=release_surface();assert s['status']=='established';assert s['json_files_pinned']==68;assert sum(s['root_acceptance_outcome_counts'].values())==0;assert s['payload_or_process_summary']['token_counts']['verified']==700;assert s['payload_or_process_summary']['token_counts']['satisfiable']==706
def test_release_surface_status_mutation_fails():
 d=load();d['external_surfaces']['release artifact']['status']='not_established';assert mutate(d)['outcome']=='not_established'
def test_release_payload_count_mutation_fails():
 d=load();d['external_surfaces']['release artifact']['payload_or_process_summary']['token_counts']['verified']=699;assert mutate(d)['outcome']=='not_established'
def test_release_pin_requires_asset_digest_and_size(tmp_path):
 import shutil
 src=Path('evidence/release-artifact-v0.7.3');dst=tmp_path/'evidence/release-artifact-v0.7.3';shutil.copytree(src,dst);pin=json.loads((dst/'PINNED_SOURCE.json').read_text());pin['asset_sha256']='';pin['asset_byte_count']=0;(dst/'PINNED_SOURCE.json').write_text(json.dumps(pin))
 from scripts.validate_acceptance_vocabulary_audit import release_artifact_surface
 profile=json.loads(Path('profiles/acceptance-vocabulary-taxonomy/v0.json').read_text());s,problems=release_artifact_surface(tmp_path,profile);assert s['status']=='not_established';assert any('release asset pin missing or malformed' in x for x in problems)

def test_all_pinned_release_files_are_tracked():
 import subprocess
 pin=json.loads(Path('evidence/release-artifact-v0.7.3/PINNED_SOURCE.json').read_text());tracked=set(subprocess.check_output(['git','ls-files','evidence/release-artifact-v0.7.3/extracted-json'],text=True).splitlines());missing=[row['path'] for row in pin['files'] if 'evidence/release-artifact-v0.7.3/extracted-json/'+row['path'] not in tracked];assert not missing,missing

def test_report_preserves_scope_boundary():
 t=Path('docs/analysis/2026-12-06-acceptance-vocabulary-consumer-audit.md').read_text();assert 'payload/process statuses are not acceptance verdicts' in t and 'not semantic equivalence' in t

def test_evidence_tree_checkout_is_binary_pinned():
    lines=(Path(__file__).resolve().parents[1]/'.gitattributes').read_text().splitlines()
    assert 'evidence/** binary' in lines
    assert not any(line.startswith('evidence/') and line!='evidence/** binary' for line in lines)
