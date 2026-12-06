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
