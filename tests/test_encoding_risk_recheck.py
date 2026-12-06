import json,shutil
from pathlib import Path
import scripts.validate_encoding_risk_recheck as v
ROOT=Path(__file__).resolve().parents[1]
def build(tmp_path,mutate=None):
 w=tmp_path/'repo';shutil.copytree(ROOT/'evidence/encoding-risk-recheck',w/'evidence/encoding-risk-recheck');x=json.loads((ROOT/'metrics/encoding-risk-recheck/v0.json').read_text())
 if mutate:mutate(x)
 o=w/'metrics/encoding-risk-recheck';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x,sort_keys=True));return w,o/'v0.json'
def test_valid():assert v.validate(ROOT,ROOT/'metrics/encoding-risk-recheck/v0.json')['outcome']=='verified'
def test_inventory():x=v.validate(ROOT,ROOT/'metrics/encoding-risk-recheck/v0.json');assert x['inventory']=={'checks':12,'arm_count':4}
def test_rep_b_counts():x=json.loads((ROOT/'metrics/encoding-risk-recheck/v0.json').read_text());assert x['arms']['rep-B']['risk_rows']==53 and x['arms']['rep-B']['fixed_counts']=={'refuted':21,'proven':31,'inconclusive':1}
def test_target_rounds_exact():x=json.loads((ROOT/'metrics/encoding-risk-recheck/v0.json').read_text());assert x['arms']['rep-B']['target_rounds']['TS02-D05']==[1,4] and x['arms']['first-B']['target_rounds']['TS02-D05']==[4] and x['arms']['rep-B']['target_rounds']['RS03-D01']==[1,2,3,4,5]
def test_ts02_absent_in_a():x=json.loads((ROOT/'metrics/encoding-risk-recheck/v0.json').read_text());assert not x['arms']['rep-A']['target_rounds']['TS02-D05'] and not x['arms']['first-A']['target_rounds']['TS02-D05']
def test_inconclusive_boundary():x=json.loads((ROOT/'metrics/encoding-risk-recheck/v0.json').read_text());assert x['producer_claim_assessment']['risk_fixed_inconclusive_rows']==10 and x['producer_claim_assessment']['all_rows_fixed_inconclusive_rows']==95 and 'not an unevaluated checker row' in x['producer_claim_assessment']['note']
def test_mutation(tmp_path):
 def m(x):x['checks']['rep_b_counts_exact']=False
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_bool_type_mutation(tmp_path):
 def m(x):x['checks']['all_rows_355']=1
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_replay_mutation(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/encoding-risk-recheck/ensures-encoding-replay.json';p.write_bytes(p.read_bytes()+b' ');assert v.validate(w,a)['problems']
def test_missing_replay(tmp_path):
 w,a=build(tmp_path);(w/'evidence/encoding-risk-recheck/ensures-encoding-replay.json').unlink();assert v.validate(w,a)['problems']
def test_duplicate_pinlist_rejected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/encoding-risk-recheck/CONSUMER_PINLIST.sha256';first=p.read_text().splitlines()[0];p.write_text(first+'\n'+p.read_text());assert v.validate(w,a)['problems']
def test_duplicate_key_rejected(tmp_path):
 w,a=build(tmp_path);(w/'metrics/encoding-risk-recheck/v0.json').write_text('{"a":1,"a":2}');assert v.validate(w,a)['problems']
def test_binary_evidence_rule():assert 'evidence/** binary' in (ROOT/'.gitattributes').read_text().splitlines()
