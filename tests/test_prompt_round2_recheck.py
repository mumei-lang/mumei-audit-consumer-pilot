import json,shutil
from pathlib import Path
import scripts.validate_prompt_round2_recheck as v
ROOT=Path(__file__).resolve().parents[1];ART=ROOT/'metrics/prompt-round2-recheck/v0.json'
def metric():return json.loads(ART.read_text())
def write(tmp,x):
 p=tmp/'x.json';p.write_text(json.dumps(x,sort_keys=True));return p
def mismatch(tmp,mut):
 x=metric();mut(x);r=v.validate(ROOT,write(tmp,x));return r['outcome']=='not_established' and 'independent recomputation mismatch' in r['problems']
def build(tmp):
 w=tmp/'repo';shutil.copytree(ROOT/'evidence/prompt-round2-recheck',w/'evidence/prompt-round2-recheck');x=metric();o=w/'metrics/prompt-round2-recheck';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x,sort_keys=True));return w,o/'v0.json'
def test_valid():assert v.validate(ROOT,ART)['outcome']=='verified'
def test_inventory():
 r=v.validate(ROOT,ART)['inventory'];assert r['artifact_pins']==[10,10];assert r['A_fa']==[1,3,3,2,2];assert r['B_fa']==[2,2,0,1,2];assert r['paired_mean']==0.8;assert r['interval']==[-0.4,2.0];assert r['guardrail_regression']==-2.0
def test_a_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['series']['A'].__setitem__('false_acceptance',[1,3,3,2,1]))
def test_b_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['series']['B'].__setitem__('false_acceptance',[2,2,0,1,1]))
def test_interval_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['paired'].__setitem__('bootstrap_percentile_interval_python_random_seed0',[-0.2,2.2]))
def test_guardrail_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['paired'].__setitem__('both_right_mean_regression',-1.9))
def test_completion_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['completion'].__setitem__('all_usage_attempts_one',False))
def test_probe_boundary_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['not_independently_byte_established'].__setitem__('provider_probe_http200','established'))
def test_vacuity_boundary_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['not_independently_byte_established'].__setitem__('antecedent_vacuity_survival','established'))
def test_report_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['analysis_doc'].__setitem__('rule3_applied',False))
def test_duplicate_key_rejected(tmp_path):
 p=tmp_path/'dup.json';p.write_text('{"schema":1,"schema":2}');assert v.validate(ROOT,p)['outcome']=='not_established'
def test_artifact_mutation(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/prompt-round2-recheck/producer/artifacts/round2-armA.json';p.write_bytes(p.read_bytes()+b' ');assert v.validate(w,a)['problems']
def test_missing_patch(tmp_path):
 w,a=build(tmp_path);(w/'evidence/prompt-round2-recheck/demo-794.patch').unlink();assert v.validate(w,a)['problems']
def test_patch_mutation(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/prompt-round2-recheck/demo-794.patch';p.write_bytes(p.read_bytes()+b'x');assert v.validate(w,a)['problems']
def test_duplicate_pinlist_entry_rejected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/prompt-round2-recheck/CONSUMER_PINLIST.sha256';first=p.read_text().splitlines()[0];p.write_text(first+'\n'+p.read_text());assert v.validate(w,a)['problems']
def test_binary_evidence_rule():assert 'evidence/** binary' in (ROOT/'.gitattributes').read_text().splitlines()
def test_pinlist_complete():
 r=ROOT/'evidence/prompt-round2-recheck';a={str(p.relative_to(r)) for p in r.rglob('*') if p.is_file() and p.name not in {'CONSUMER_PINLIST.sha256','.gitattributes'}};l={x.split(maxsplit=2)[2] for x in (r/'CONSUMER_PINLIST.sha256').read_text().splitlines()};assert a==l
def test_false_acceptance_semantics_exclude_fixed_not_proven():
 x=metric();assert any('SOL01-D08' in r['buggy_proven_fixed_not_proven_ids'] for r in x['series']['A']['rounds'])
