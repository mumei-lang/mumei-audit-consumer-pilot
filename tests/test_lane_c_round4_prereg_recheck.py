import json,shutil
from pathlib import Path
import scripts.validate_lane_c_round4_prereg_recheck as v
ROOT=Path(__file__).resolve().parents[1]
def build(tmp_path,mutate=None):
 w=tmp_path/'repo';shutil.copytree(ROOT/'evidence/lane-c-round4-prereg-recheck',w/'evidence/lane-c-round4-prereg-recheck');x=json.loads((ROOT/'metrics/lane-c-round4-prereg-recheck/v0.json').read_text())
 if mutate:mutate(x)
 o=w/'metrics/lane-c-round4-prereg-recheck';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x,sort_keys=True));return w,o/'v0.json'
def test_valid():assert v.validate(ROOT,ROOT/'metrics/lane-c-round4-prereg-recheck/v0.json')['outcome']=='verified'
def test_inventory():x=v.validate(ROOT,ROOT/'metrics/lane-c-round4-prereg-recheck/v0.json');assert x['inventory']['checks']==14
def test_key_checks():x=json.loads((ROOT/'metrics/lane-c-round4-prereg-recheck/v0.json').read_text());assert all(x['checks'][k] for k in ['pins_exact','temperature_zero_exact','llm_call_gate_exact','round2_symmetric_round3_excluded'])
def test_mutation(tmp_path):
 def m(x):x['checks']['temperature_zero_exact']=False
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_bool_type_mutation(tmp_path):
 def m(x):x['checks']['pins_exact']=1
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_doc_mutation(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/lane-c-round4-prereg-recheck/2026-12-06-lane-c-round4-preregistration.md';p.write_bytes(p.read_bytes()+b' ');assert v.validate(w,a)['problems']
def test_missing_doc(tmp_path):
 w,a=build(tmp_path);(w/'evidence/lane-c-round4-prereg-recheck/2026-12-06-lane-c-round4-preregistration.md').unlink();assert v.validate(w,a)['problems']
def test_duplicate_pinlist_rejected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/lane-c-round4-prereg-recheck/CONSUMER_PINLIST.sha256';first=p.read_text().splitlines()[0];p.write_text(first+'\n'+p.read_text());assert v.validate(w,a)['problems']
def test_duplicate_key_rejected(tmp_path):
 w,a=build(tmp_path);(w/'metrics/lane-c-round4-prereg-recheck/v0.json').write_text('{"a":1,"a":2}');assert v.validate(w,a)['problems']
def test_binary_evidence_rule():assert 'evidence/** binary' in (ROOT/'.gitattributes').read_text().splitlines()
def test_boundary():assert 'never measurement execution' in json.loads((ROOT/'metrics/lane-c-round4-prereg-recheck/v0.json').read_text())['boundary']
