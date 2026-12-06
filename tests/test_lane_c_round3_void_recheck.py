import json,shutil
from pathlib import Path
import scripts.validate_lane_c_round3_void_recheck as v
ROOT=Path(__file__).resolve().parents[1]
def build(tmp_path,mutate=None):
 w=tmp_path/'repo';shutil.copytree(ROOT/'evidence/lane-c-round3-void-recheck',w/'evidence/lane-c-round3-void-recheck');x=json.loads((ROOT/'metrics/lane-c-round3-void-recheck/v0.json').read_text())
 if mutate:mutate(x)
 o=w/'metrics/lane-c-round3-void-recheck';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x,sort_keys=True));return w,o/'v0.json'
def test_valid():x=v.validate(ROOT,ROOT/'metrics/lane-c-round3-void-recheck/v0.json');assert x['outcome']=='verified'
def test_shape():x=v.validate(ROOT,ROOT/'metrics/lane-c-round3-void-recheck/v0.json');assert x['inventory']['llm_every_report']==5 and x['inventory']['no_llm_call']==14
def test_specimens():x=v.validate(ROOT,ROOT/'metrics/lane-c-round3-void-recheck/v0.json');assert x['inventory']['specimens']==21 and x['inventory']['manifest_entries']==160
def test_call_mutation(tmp_path):
 def m(x):x['llm_call_table']['specimens/python/py-05-intutils']['planted_calls']=1
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_bool_type_mutation(tmp_path):
 def m(x):x['run']['specimens']=True
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_void_status_mutation(tmp_path):
 def m(x):x['void_decision_support']['report_declares_void']=False
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_missing_audit(tmp_path):
 w,a=build(tmp_path);(w/'evidence/lane-c-round3-void-recheck/producer/artifacts/specimens/python/py-05-intutils/audit.json').unlink();assert v.validate(w,a)['problems']
def test_manifest_byte_mutation(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/lane-c-round3-void-recheck/producer/run.json';x=json.loads(p.read_text());x['mutation_probe']=True;p.write_text(json.dumps(x));assert v.validate(w,a)['problems']
def test_duplicate_key_rejected(tmp_path):
 w,a=build(tmp_path);(w/'metrics/lane-c-round3-void-recheck/v0.json').write_text('{"schema":1,"schema":2}');assert v.validate(w,a)['problems']
def test_pinlist_complete():
 r=ROOT/'evidence/lane-c-round3-void-recheck';a={str(p.relative_to(r)) for p in r.rglob('*') if p.is_file() and p.name!='CONSUMER_PINLIST.sha256'};l={x.split(maxsplit=2)[2] for x in (r/'CONSUMER_PINLIST.sha256').read_text().splitlines()};assert a==l

def test_duplicate_pinlist_entry_rejected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/lane-c-round3-void-recheck/CONSUMER_PINLIST.sha256';first=p.read_text().splitlines()[0];p.write_text(first+'\n'+p.read_text());assert v.validate(w,a)['problems']
