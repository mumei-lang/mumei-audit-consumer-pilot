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
