import json,shutil
from pathlib import Path
import scripts.validate_antecedent_exclusion_recheck as v
ROOT=Path(__file__).resolve().parents[1]
def build(tmp_path,mutate=None):
 w=tmp_path/'repo';shutil.copytree(ROOT/'evidence/antecedent-exclusion-recheck',w/'evidence/antecedent-exclusion-recheck');x=json.loads((ROOT/'metrics/antecedent-exclusion-recheck/v0.json').read_text())
 if mutate:mutate(x)
 o=w/'metrics/antecedent-exclusion-recheck';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x,sort_keys=True));return w,o/'v0.json'
def test_valid():assert v.validate(ROOT,ROOT/'metrics/antecedent-exclusion-recheck/v0.json')['outcome']=='verified'
def test_inventory():x=v.validate(ROOT,ROOT/'metrics/antecedent-exclusion-recheck/v0.json');assert x['inventory']=={'checks':8,'artifact_count':20}
def test_summary_recomputed():x=json.loads((ROOT/'metrics/antecedent-exclusion-recheck/v0.json').read_text());assert x['recomputed_summary']['initial/round1-armA']['cases']==71 and x['recomputed_summary']['initial/round3-armB']['cases']==70
def test_py04_claim_consistent():x=json.loads((ROOT/'metrics/antecedent-exclusion-recheck/v0.json').read_text());assert x['producer_claim_assessment']['py04_detected_in_all_fa_rows'] is True
def test_sol03_claim_gap():x=json.loads((ROOT/'metrics/antecedent-exclusion-recheck/v0.json').read_text());assert x['producer_claim_assessment']['sol03_detected_in_all_fa_rows'] is False and 'initial/round4-armA' in x['producer_claim_assessment']['sol03_clean_fa_rows']
def test_py03_claim_gap():x=json.loads((ROOT/'metrics/antecedent-exclusion-recheck/v0.json').read_text());assert x['producer_claim_assessment']['py03_detection_confined_to_doc_rounds_3_5'] is False and x['producer_claim_assessment']['py03_detected_rounds']==[1,5] and x['producer_claim_assessment']['py03_detected_rows']==['initial/round1-armB','initial/round5-armB','replication/round5-armB']
def test_rate_range():x=json.loads((ROOT/'metrics/antecedent-exclusion-recheck/v0.json').read_text());assert x['producer_claim_assessment']['both_right_fire_rate_range']==[0.204,0.314]
def test_mutation(tmp_path):
 def m(x):x['checks']['summary_recomputation_exact']=False
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_bool_type_mutation(tmp_path):
 def m(x):x['checks']['artifact_count_20']=1
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_evaluation_mutation(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/antecedent-exclusion-recheck/antecedent-exclusion-lint-evaluation.json';p.write_bytes(p.read_bytes()+b' ');assert v.validate(w,a)['problems']
def test_missing_evaluation(tmp_path):
 w,a=build(tmp_path);(w/'evidence/antecedent-exclusion-recheck/antecedent-exclusion-lint-evaluation.json').unlink();assert v.validate(w,a)['problems']
def test_duplicate_pinlist_rejected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/antecedent-exclusion-recheck/CONSUMER_PINLIST.sha256';first=p.read_text().splitlines()[0];p.write_text(first+'\n'+p.read_text());assert v.validate(w,a)['problems']
def test_duplicate_key_rejected(tmp_path):
 w,a=build(tmp_path);(w/'metrics/antecedent-exclusion-recheck/v0.json').write_text('{"a":1,"a":2}');assert v.validate(w,a)['problems']
def test_binary_evidence_rule():assert 'evidence/** binary' in (ROOT/'.gitattributes').read_text().splitlines()
