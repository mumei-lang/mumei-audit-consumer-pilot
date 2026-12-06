import json,shutil
from pathlib import Path
import scripts.validate_antecedent_correction_recheck as v
ROOT=Path(__file__).resolve().parents[1]
def build(tmp_path,mutate=None):
 w=tmp_path/'repo';shutil.copytree(ROOT/'evidence/antecedent-correction-recheck',w/'evidence/antecedent-correction-recheck');shutil.copytree(ROOT/'evidence/antecedent-exclusion-recheck',w/'evidence/antecedent-exclusion-recheck');x=json.loads((ROOT/'metrics/antecedent-correction-recheck/v0.json').read_text())
 if mutate:mutate(x)
 o=w/'metrics/antecedent-correction-recheck';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x,sort_keys=True));return w,o/'v0.json'
def test_valid():assert v.validate(ROOT,ROOT/'metrics/antecedent-correction-recheck/v0.json')['outcome']=='verified'
def test_inventory():x=v.validate(ROOT,ROOT/'metrics/antecedent-correction-recheck/v0.json');assert x['inventory']=={'artifact_count':20,'case_count':71,'checks':20}
def test_sol03_stats():x=json.loads((ROOT/'metrics/antecedent-correction-recheck/v0.json').read_text());s=x['corrected_statistics']['sol03'];assert s['fa_total']==14 and len(s['detected'])==9 and len(s['clean'])==5
def test_py03_stats():x=json.loads((ROOT/'metrics/antecedent-correction-recheck/v0.json').read_text());s=x['corrected_statistics']['py03'];assert s['fa_total']==19 and len(s['detected'])==3 and s['rounds']==[1,5]
def test_range():x=json.loads((ROOT/'metrics/antecedent-correction-recheck/v0.json').read_text());assert x['corrected_statistics']['both_right_min']['fired']==10 and x['corrected_statistics']['both_right_max']['rows']==51
def test_matrix_rederivation():x=json.loads((ROOT/'metrics/antecedent-correction-recheck/v0.json').read_text());assert x['checks']['matrix_exact_rederivation'] is True
def test_mutation(tmp_path):
 def m(x):x['checks']['py03_correction_exact']=False
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_bool_type_mutation(tmp_path):
 def m(x):x['checks']['matrix_exact_rederivation']=1
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_matrix_mutation(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/antecedent-correction-recheck/antecedent-exclusion-lint-per-case-matrix.json';p.write_bytes(p.read_bytes()+b' ');assert v.validate(w,a)['problems']
def test_missing_matrix(tmp_path):
 w,a=build(tmp_path);(w/'evidence/antecedent-correction-recheck/antecedent-exclusion-lint-per-case-matrix.json').unlink();assert v.validate(w,a)['problems']
def test_original_mutation(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/antecedent-exclusion-recheck/antecedent-exclusion-lint-evaluation.json';p.write_bytes(p.read_bytes()+b' ');assert v.validate(w,a)['problems']
def test_duplicate_pinlist_rejected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/antecedent-correction-recheck/CONSUMER_PINLIST.sha256';first=p.read_text().splitlines()[0];p.write_text(first+'\n'+p.read_text());assert v.validate(w,a)['problems']
def test_duplicate_key_rejected(tmp_path):
 w,a=build(tmp_path);(w/'metrics/antecedent-correction-recheck/v0.json').write_text('{"a":1,"a":2}');assert v.validate(w,a)['problems']
def test_binary_evidence_rule():assert 'evidence/** binary' in (ROOT/'.gitattributes').read_text().splitlines()
