import json,shutil
from pathlib import Path
import scripts.validate_fa_correction_recheck as v
ROOT=Path(__file__).resolve().parents[1]
def build(tmp_path,mutate=None):
 w=tmp_path/'repo';shutil.copytree(ROOT/'evidence/fa-correction-recheck',w/'evidence/fa-correction-recheck');shutil.copytree(ROOT/'evidence/prompt-strengthening-recheck',w/'evidence/prompt-strengthening-recheck')
 x=json.loads((ROOT/'metrics/fa-correction-recheck/v0.json').read_text())
 if mutate:mutate(x)
 out=w/'metrics/fa-correction-recheck';out.mkdir(parents=True);(out/'v0.json').write_text(json.dumps(x,sort_keys=True));return w,out/'v0.json'
def test_valid():assert v.validate(ROOT,ROOT/'metrics/fa-correction-recheck/v0.json')['outcome']=='verified'
def test_rows():x=v.validate(ROOT,ROOT/'metrics/fa-correction-recheck/v0.json');assert x['inventory']['correction_rows_matching']==4
def test_defect_first():x=v.validate(ROOT,ROOT/'metrics/fa-correction-recheck/v0.json');assert x['inventory']['first_run_defect_faB']==[3,0,2,3,2]
def test_patch_digest():x=json.loads((ROOT/'metrics/fa-correction-recheck/v0.json').read_text());assert x['producer_correction']['patch']['sha256']=='e2ea01a820067314e87af4aaac220d9eb2b4ecb80e71b4d862be915da0105e59'
def test_count_mutation(tmp_path):
 def m(x):x['independent_recomputation']['first_run']['defect_acceptance']['faB'][0]=2
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_bool_type_mutation(tmp_path):
 def m(x):x['producer_correction']['additive_not_rewrite']=1
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_not_established_mutation(tmp_path):
 def m(x):x['domain_lint_evidence_surviving']['evidence_surviving_mean']='verified'
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_missing_patch(tmp_path):
 w,a=build(tmp_path);(w/'evidence/fa-correction-recheck/demo-782.patch').unlink();assert v.validate(w,a)['problems']
def test_measurement_byte_mutation_detected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/prompt-strengthening-recheck/producer/multiround/round1-armB.json';x=json.loads(p.read_text());x['rows_replaced_for_mutation']=True;p.write_text(json.dumps(x));assert v.validate(w,a)['problems']
def test_correction_document_digest_detected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/fa-correction-recheck/correction.md';p.write_text(p.read_text().replace('[−0.2, 2.8]','[0.0, 2.8]'));assert v.validate(w,a)['problems']
def test_any_sha256_pin_detected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/fa-correction-recheck/domain-lint-remeasurement.md';p.write_text(p.read_text()+'\ninput sha256: '+'a'*64+'\n');assert v.validate(w,a)['problems']
def test_duplicate_key_rejected(tmp_path):
 w,a=build(tmp_path);(w/'metrics/fa-correction-recheck/v0.json').write_text('{"schema":1,"schema":2}');assert v.validate(w,a)['problems']
def test_pinlist_complete():
 root=ROOT/'evidence/fa-correction-recheck';actual={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p.name!='CONSUMER_PINLIST.sha256'};listed={x.split(maxsplit=2)[2] for x in (root/'CONSUMER_PINLIST.sha256').read_text().splitlines()};assert actual==listed
