import json
from pathlib import Path
from scripts.validate_evidence_join_longitudinal_matrix import validate
A=Path('metrics/evidence-join-longitudinal/v0.json')
def test_committed():
 r=validate(Path('.'),A);assert r['outcome']=='verified',r['problems'];assert r['inventory']['rows']==9
def test_count_mutation_fails(tmp_path):
 d=json.loads(A.read_text());d['rows'][0]['unresolved']=0;p=tmp_path/'x.json';p.write_text(json.dumps(d));assert validate(Path('.'),p)['outcome']=='not_established'
def test_digest_mutation_fails(tmp_path):
 d=json.loads(A.read_text());d['rows'][0]['sha256']='0'*64;p=tmp_path/'x.json';p.write_text(json.dumps(d));assert validate(Path('.'),p)['outcome']=='not_established'
