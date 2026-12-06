import json,sys
from pathlib import Path
sys.path.insert(0,'scripts')
import validate_round7_byte_import_recheck as v
A=Path('metrics/round7-byte-import-recheck/v0.json')
def val():return v.validate(Path('.'),A)
def test_verified():r=val();assert r['outcome']=='verified' and not r['problems']
def test_counts():r=val();assert r['summary']['import_entries']==650 and r['summary']['consumer_byte_matches']==642;assert r['summary']['chains']['naturalistic']['closure_hits']==58;assert r['summary']['chains']['protection']['closure_hits']==29
def test_mutation():
 d=json.loads(A.read_text());d['producer_import_index']['consumer_byte_matches']=650;p=Path('/tmp/r7mut.json');p.write_text(json.dumps(d));assert v.validate(Path('.'),p)['outcome']=='not_established'
def test_invalid():
 p=Path('/tmp/r7bad.json');p.write_text('{');assert v.validate(Path('.'),p)['outcome']=='not_established'
def test_lane_registered():
 t=Path('.github/workflows/consumer-semantics.yml').read_text();assert 'test_round7_byte_import_recheck.py' in t and 'scripts/validate_round7_byte_import_recheck.py' in t and 'evidence/round7-byte-import-recheck/**' in t and 'metrics/round7-byte-import-recheck/**' in t
def test_boundary():
 d=json.loads(A.read_text());assert 'never correctness' in d['producer_claim_assessment']['boundary'] and 'post-hoc' in d['producer_claim_assessment']['post_hoc_boundary']
