import json
from pathlib import Path
from scripts.validate_v074_tag_decision_evidence_index import validate
A=Path('metrics/v074-tag-decision-evidence-index/v0.json')
def test_committed():
 r=validate(Path('.'),A);assert r['outcome']=='verified',r['problems'];assert r['inventory']['entries']==13
def test_status_mutation_fails(tmp_path):
 d=json.loads(A.read_text());d['entries'][0]['verification_status']='partial';p=tmp_path/'x.json';p.write_text(json.dumps(d));assert validate(Path('.'),p)['outcome']=='not_established'
def test_digest_mutation_fails(tmp_path):
 d=json.loads(A.read_text())
 for e in d['entries']:
  for q in e['digest_pins']:
   if q['sha256'] is not None:q['sha256']='0'*64;break
  else:continue
  break
 p=tmp_path/'x.json';p.write_text(json.dumps(d));assert validate(Path('.'),p)['outcome']=='not_established'
