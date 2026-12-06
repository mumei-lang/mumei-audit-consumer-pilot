import json
from pathlib import Path
from scripts.validate_v074_release_readiness_inventory_drift import validate
A=Path('profiles/v074-readiness-inventory-drift/v0.json')
def test_committed():assert validate(Path('.'),A)['outcome']=='verified'
def test_digest_drift_fails(tmp_path):
 d=json.loads(A.read_text())
 for x in d['pins']:
  if x['sha256'] is not None:x['sha256']='0'*64;break
 p=tmp_path/'x.json';p.write_text(json.dumps(d));assert validate(Path('.'),p)['outcome']=='not_established'
def test_missing_pin_fails(tmp_path):
 d=json.loads(A.read_text());d['pins']=d['pins'][1:]
 p=tmp_path/'x.json';p.write_text(json.dumps(d));assert validate(Path('.'),p)['outcome']=='not_established'
