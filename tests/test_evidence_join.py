import json
from pathlib import Path
from scripts.evidence_join import build_examples,validate

def test_native_join_shape_validates(): assert validate(build_examples()[0],Path('.'))['outcome']=='verified'
def test_t7_join_shape_validates(): assert validate(build_examples()[1],Path('.'))['outcome']=='verified'
def test_digest_mismatch_rejected(): d=build_examples()[0]; d['artifacts'][0]['sha256']='0'*64; assert validate(d,Path('.'))['outcome']=='not_established'
def test_missing_edge_reference_rejected(): d=build_examples()[0]; d['edges'][0]['to_artifact']='missing'; assert validate(d,Path('.'))['outcome']=='not_established'
def test_assumption_requires_opt_in(): d=build_examples()[0]; d['edges'][0]['edge_kind']='assumed_correspondence'; assert validate(d,Path('.'))['outcome']=='not_established'
def test_exact_keys_rejected(): d=build_examples()[0]; d['extra']=1; assert validate(d,Path('.'))['outcome']=='not_established'
def test_generated_files_validate(): p=Path('evidence/evidence-join/native-object-acceptance-v0.json'); assert validate(json.loads(p.read_text()),Path('.'))['outcome']=='verified'
def test_semantic_upgrade_not_present(): assert all(e['establishment']!='established' or e['edge_kind']!='proof_certificate_binding' for j in build_examples() for e in j['edges'])


def test_round7_real_joins_validate_and_inventory():
 for lane,edges,unresolved in [('protection',8,2),('naturalistic',10,2)]:
  p=Path(f'evidence/evidence-join/round7-{lane}-real-v0.json'); r=validate(json.loads(p.read_text()),Path('.'))
  assert r['outcome']=='verified',r['problems']
  assert r['inventory']['edges']==edges and r['inventory']['unresolved']==unresolved
  assert r['inventory']['blocking_unresolved']==2

def test_round7_join_digest_mutation_fails():
 d=json.loads(Path('evidence/evidence-join/round7-protection-real-v0.json').read_text()); d['artifacts'][0]['sha256']='0'*64
 assert validate(d,Path('.'))['outcome']=='not_established'

def test_round7_join_unresolved_reference_mutation_fails():
 d=json.loads(Path('evidence/evidence-join/round7-protection-real-v0.json').read_text()); d['unresolved'][0]['artifact_pair'][0]='missing'
 assert validate(d,Path('.'))['outcome']=='not_established'


def test_rounds456_real_joins_validate_and_inventory():
 expected={'round4':(6,2,0.25),'round5':(6,2,0.25),'round6':(4,2,1/3)}
 for rnd,(edges,unresolved,rate) in expected.items():
  p=Path(f'evidence/evidence-join/{rnd}-real-v0.json');r=validate(json.loads(p.read_text()),Path('.'))
  assert r['outcome']=='verified',r['problems']
  assert r['inventory']['edges']==edges and r['inventory']['unresolved']==unresolved
  assert r['inventory']['blocking_unresolved']==2
  assert abs(r['inventory']['blocking_unresolved_rate']-rate)<1e-9

def test_round6_join_digest_mutation_fails():
 d=json.loads(Path('evidence/evidence-join/round6-real-v0.json').read_text());d['artifacts'][0]['sha256']='0'*64
 assert validate(d,Path('.'))['outcome']=='not_established'

def test_rounds456_do_not_hide_executor_or_log_gaps():
 for rnd in ('round4','round5','round6'):
  d=json.loads(Path(f'evidence/evidence-join/{rnd}-real-v0.json').read_text())
  assert any('execution-log' in u['reason'] or 'execution log' in str(u['required_evidence']) for u in d['unresolved'])
  assert any('replay' in u['reason'] for u in d['unresolved'])

def test_machine_tv_join_validates_and_inventory():
 p=Path('evidence/evidence-join/machine-tv-instruction-stream-v0.json');r=validate(json.loads(p.read_text()),Path('.'))
 assert r['outcome']=='verified',r['problems']
 assert r['inventory']['edges']==1 and r['inventory']['unresolved']==0 and r['inventory']['blocking_unresolved']==0

def test_machine_tv_join_digest_mutation_fails():
 d=json.loads(Path('evidence/evidence-join/machine-tv-instruction-stream-v0.json').read_text());d['artifacts'][0]['sha256']='0'*64
 assert validate(d,Path('.'))['outcome']=='not_established'


def test_machine_tv_multispecimen_joins_validate():
 for slug,artifacts in [('mul',4),('max',4)]:
  p=Path(f'evidence/evidence-join/machine-tv-instruction-stream-{slug}-v0.json');r=validate(json.loads(p.read_text()),Path('.'))
  assert r['outcome']=='verified',r['problems']
  assert r['inventory']['edges']==1 and r['inventory']['unresolved']==0

def test_machine_tv_max_join_digest_mutation_fails():
 d=json.loads(Path('evidence/evidence-join/machine-tv-instruction-stream-max-v0.json').read_text());d['artifacts'][1]['sha256']='0'*64
 assert validate(d,Path('.'))['outcome']=='not_established'


def test_machine_tv_load_join_validates():
 p=Path('evidence/evidence-join/machine-tv-instruction-stream-load-v0.json');r=validate(json.loads(p.read_text()),Path('.'))
 assert r['outcome']=='verified',r['problems'];assert r['inventory']['edges']==1 and r['inventory']['unresolved']==0


def test_missing_taxonomy_rejected():
 d=build_examples()[0];del d['edges'][0]['taxonomy'];assert validate(d,Path('.'))['outcome']=='not_established'

def test_semantic_equality_taxonomy_rejected():
 d=build_examples()[0];d['edges'][0]['taxonomy']='semantic_equality';assert validate(d,Path('.'))['outcome']=='not_established'

def test_translation_validation_taxonomy_rejected():
 d=build_examples()[0];d['edges'][0]['taxonomy']='translation_validation';assert validate(d,Path('.'))['outcome']=='not_established'

def test_taxonomy_kind_mismatch_rejected():
 d=build_examples()[0];d['edges'][0]['taxonomy']='content_identity';assert validate(d,Path('.'))['outcome']=='not_established'

def test_committed_join_taxonomy_inventory_honest():
 for p in Path('evidence/evidence-join').glob('*.json'):
  d=json.loads(p.read_text())
  if 'edges' not in d:continue
  assert all(e['taxonomy'] in {'finite_observation','producer_declared','unsupported'} for e in d['edges'])
  assert not any(e['taxonomy'] in {'semantic_equality','translation_validation'} for e in d['edges'])
