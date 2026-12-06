import json,shutil
from pathlib import Path
import scripts.validate_callee_precondition_recheck as v
ROOT=Path(__file__).resolve().parents[1]
def build(tmp_path,mutate=None):
 w=tmp_path/'repo';shutil.copytree(ROOT/'evidence/callee-precondition-recheck',w/'evidence/callee-precondition-recheck');x=json.loads((ROOT/'metrics/callee-precondition-recheck/v0.json').read_text())
 if mutate:mutate(x)
 o=w/'metrics/callee-precondition-recheck';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x,sort_keys=True));return w,o/'v0.json'
def test_valid():assert v.validate(ROOT,ROOT/'metrics/callee-precondition-recheck/v0.json')['outcome']=='verified'
def test_inventory():x=v.validate(ROOT,ROOT/'metrics/callee-precondition-recheck/v0.json');assert x['inventory']['coverage_7of71']=='not_byte_established' and x['inventory']['checks']==11
def test_doc_count_gap_recorded():x=json.loads((ROOT/'metrics/callee-precondition-recheck/v0.json').read_text());assert x['producer_doc_claims']['case_rows_354_per_arm_per_run_consistent'] is False and x['producer_doc_claims']['observed_rows_per_arm']['rep-A']==355
def test_unique_ids_semantics():
 x=json.loads((ROOT/'metrics/callee-precondition-recheck/v0.json').read_text());assert x['arms']['rep-B']['unique_ids_per_round'] is True and x['arms']['rep-B']['complete_71_cases_per_round'] is False and x['arms']['rep-B']['unique_case_counts_by_round']['3']==70
def test_detection_rows():x=json.loads((ROOT/'metrics/callee-precondition-recheck/v0.json').read_text());assert x['arms']['rep-B']['rs01d05_risk_rounds']==[1,2,3,4,5] and x['arms']['first-B']['rs01d05_fixed_on_risk']==['refuted']
def test_scoped_false_alarms():x=json.loads((ROOT/'metrics/callee-precondition-recheck/v0.json').read_text());assert sum(a['scoped_false_alarm_rows'] for a in x['arms'].values())==0
def test_mutation(tmp_path):
 def m(x):x['checks']['rep_b_detection_5of5']=False
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_bool_type_mutation(tmp_path):
 def m(x):x['checks']['first_a_no_risk']=1
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_replay_mutation(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/callee-precondition-recheck/callee-precondition-discharge-replay.json';p.write_bytes(p.read_bytes()+b'x');assert v.validate(w,a)['problems']
def test_missing_replay(tmp_path):
 w,a=build(tmp_path);(w/'evidence/callee-precondition-recheck/callee-precondition-discharge-replay.json').unlink();assert v.validate(w,a)['problems']
def test_duplicate_pinlist_rejected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/callee-precondition-recheck/CONSUMER_PINLIST.sha256';first=p.read_text().splitlines()[0];p.write_text(first+'\n'+p.read_text());assert v.validate(w,a)['problems']
def test_duplicate_key_rejected(tmp_path):
 w,a=build(tmp_path);(w/'metrics/callee-precondition-recheck/v0.json').write_text('{"a":1,"a":2}');assert v.validate(w,a)['problems']
def test_binary_evidence_rule():assert 'evidence/** binary' in (ROOT/'.gitattributes').read_text().splitlines()
