import json
from pathlib import Path
from scripts.validate_clean_journey_longitudinal_matrix import validate
ROOT=Path(__file__).resolve().parents[1];P=ROOT/'fixtures/t7-clean-journey-longitudinal/v0.json'
def variant(fn):
 d=json.loads(P.read_text());fn(d);return d
def check(d):
 q=P.parent/'tmp.json';q.write_text(json.dumps(d));r=validate(ROOT,q);q.unlink();return r
def test_real():assert validate(ROOT,P)['outcome']=='verified'
def test_digest_mutation():
 def m(d):d['entries'][1]['key_records'][0]['sha256']='0'*64
 assert check(variant(m))['outcome']=='not_established'
def test_missing_inventory_mutation():
 def m(d):d['entries'][0]['missing_expected_records']=[]
 assert check(variant(m))['outcome']=='not_established'
def test_synthetic_sixth_rejected():
 def m(d):d['entries'].append(dict(d['entries'][0],execution='t7-sixth',ordinal=6))
 assert check(variant(m))['outcome']=='not_established'
def test_series_complete_hidden():
 def m(d):d['summary']['series_complete']='established'
 assert check(variant(m))['outcome']=='not_established'
def test_exact_keys():assert any('exact keys' in p for p in check(variant(lambda d:d.update(extra=1)))['problems'])
def test_pre_canonical_fixture_rejected():
 def m(d):d['entries'][0]['canonical_fixture_path']='fixtures/t7-fifth-real-compat/fixture.json'
 assert check(variant(m))['outcome']=='not_established'
