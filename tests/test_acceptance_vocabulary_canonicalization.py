import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import validate_acceptance_vocabulary_canonicalization as v
ROOT=Path(__file__).resolve().parents[1];P=ROOT/'profiles/acceptance-vocabulary-canonicalization/v0.json'
def test_committed_profile():assert v.validate(P)['outcome']=='verified',v.validate(P)
def variant(tmp_path,fn):
 d=json.loads(P.read_text());fn(d);p=tmp_path/'p.json';p.write_text(json.dumps(d));return v.validate(p)
def test_alias_exactness(tmp_path):assert variant(tmp_path,lambda d:d['aliases'].update({'x':'verified'}))['outcome']=='not_established'
def test_canonical_closed_set(tmp_path):assert variant(tmp_path,lambda d:d['canonical_tokens'].append('unknown'))['outcome']=='not_established'
def test_historical_rewrite_prohibited(tmp_path):assert variant(tmp_path,lambda d:d.update(historical_rewrite='allowed'))['outcome']=='not_established'
def test_boundary_required(tmp_path):assert variant(tmp_path,lambda d:d.update(boundary='none'))['outcome']=='not_established'
def test_scan_counts(tmp_path):
 p=tmp_path/'x.json';p.write_text(json.dumps({'outcome':'verified','items':[{'status':'not-established'},{'status':'not_measurable'}]}))
 r=v.scan_file(p,json.loads(P.read_text()));assert r['canonical']==2 and r['aliases']=={'not-established':1} and not r['unmapped'] and r['migration_actions'][0]['to']=='not_established'
def test_scan_case_drift_unmapped(tmp_path):
 p=tmp_path/'x.json';p.write_text('{"outcome":"Verified"}');r=v.scan_file(p,json.loads(P.read_text()));assert r['unmapped'][0]['reason']=='case drift'
def test_scan_unknown_not_unmapped(tmp_path):
 p=tmp_path/'x.json';p.write_text('{"outcome":"custom"}');r=v.scan_file(p,json.loads(P.read_text()));assert r['unmapped'][0]['reason']=='unmapped token'
def test_scan_strict_duplicate(tmp_path):
 p=tmp_path/'x.json';p.write_text('{"outcome":"verified","outcome":"verified"}');r=v.scan_file(p,json.loads(P.read_text()));assert r['problems']
def test_profile_duplicate_json(tmp_path):
 p=tmp_path/'p.json';p.write_text('{"schema":"x","schema":"x"}');assert v.validate(p)['outcome']=='not_established'

def test_case_drift_has_report_only_action(tmp_path):
 p=tmp_path/'x.json';p.write_text('{"outcome":"Verified"}');r=v.scan_file(p,json.loads(P.read_text()));assert r['migration_actions'][0]['action']=='report_only_case_canonicalize' and r['migration_actions'][0]['to']=='verified'
