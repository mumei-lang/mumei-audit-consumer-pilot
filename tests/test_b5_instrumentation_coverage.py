import json
from pathlib import Path
from scripts.validate_b5_instrumentation_coverage import validate
ROOT=Path(__file__).resolve().parents[1];P=ROOT/'metrics/b5-instrumentation-coverage/v0.json'
def variant(fn):
 d=json.loads(P.read_text());fn(d);return d
def check(d):
 q=P.parent/'tmp.json';q.write_text(json.dumps(d));r=validate(q);q.unlink();return r
def test_real():assert validate(P)['outcome']=='verified'
def test_span_missing():assert check(variant(lambda d:d['span_inventory'].pop()))['outcome']=='not_established'
def test_false_instrumented():
 def m(d):d['span_inventory'][0]['event_emission']='instrumented'
 assert check(variant(m))['outcome']=='not_established'
def test_full_coverage_hidden():
 def m(d):d['coverage_summary']['full_pipeline_coverage']='established'
 r=check(variant(m));assert any('not_established' in p for p in r['problems'])
def test_exact_keys():
 r=check(variant(lambda d:d.update(extra=1)));assert any('exact keys' in p for p in r['problems'])
def test_gap_reason_missing():
 def m(d):d['span_inventory'][0]['honest_gap_reason']=None
 r=check(variant(m));assert any('honest gap' in p for p in r['problems'])
