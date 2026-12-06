import json
from pathlib import Path
from scripts.validate_suppression_provenance_coverage import validate
ROOT=Path(__file__).resolve().parents[1]
P=ROOT/'evidence/suppression-provenance-coverage/v0.json'
def variant(fn):
 d=json.loads(P.read_text());fn(d);return d
def test_real():assert validate(P)['outcome']=='verified'
def test_schema():r=validate(P);assert r['inventory']['entries']==8
def test_entry_mutation():
 x=variant(lambda d:d['entries'][0].update(fingerprint='0'*64));(P.parent/'tmp.json').write_text(json.dumps(x));r=validate(P.parent/'tmp.json');(P.parent/'tmp.json').unlink();assert r['outcome']=='not_established'
def test_count_mutation():
 x=variant(lambda d:d['coverage'].update(suppression_records_observed=7));(P.parent/'tmp.json').write_text(json.dumps(x));r=validate(P.parent/'tmp.json');(P.parent/'tmp.json').unlink();assert any('record counts' in p for p in r['problems'])
def test_missing_rationale_hidden():
 x=variant(lambda d:d['coverage'].update(original_rationale_evidence_state='established'));(P.parent/'tmp.json').write_text(json.dumps(x));r=validate(P.parent/'tmp.json');(P.parent/'tmp.json').unlink();assert any('absence' in p for p in r['problems'])
def test_exact_keys():
 x=variant(lambda d:d.update(extra=1));(P.parent/'tmp.json').write_text(json.dumps(x));r=validate(P.parent/'tmp.json');(P.parent/'tmp.json').unlink();assert any('exact keys' in p for p in r['problems'])
