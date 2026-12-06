import json,shutil
from pathlib import Path
import scripts.validate_readiness_evidence_recheck as v
ROOT=Path(__file__).resolve().parents[1]
def build(tmp_path,mutate=None):
 work=tmp_path/'repo';shutil.copytree(ROOT/'evidence/readiness-evidence-recheck',work/'evidence/readiness-evidence-recheck')
 data=json.loads((ROOT/'metrics/readiness-evidence-recheck/v0.json').read_text())
 if mutate:mutate(data)
 out=work/'metrics/readiness-evidence-recheck';out.mkdir(parents=True);(out/'v0.json').write_text(json.dumps(data,sort_keys=True))
 return work,out/'v0.json'
def test_valid():assert v.validate(ROOT,ROOT/'metrics/readiness-evidence-recheck/v0.json')['outcome']=='verified'
def test_pin_count():x=v.validate(ROOT,ROOT/'metrics/readiness-evidence-recheck/v0.json');assert x['inventory']['patch_pins']==[18,18]
def test_doc_count():x=v.validate(ROOT,ROOT/'metrics/readiness-evidence-recheck/v0.json');assert x['inventory']['producer_docs']==7
def test_not_established_count():x=v.validate(ROOT,ROOT/'metrics/readiness-evidence-recheck/v0.json');assert x['inventory']['not_established_rechecks']==4
def test_patch_mutation(tmp_path):
 def m(x):x['patch_pins']['entries']['mumei#1688']['bytes']+=1
 w,a=build(tmp_path,m);assert 'mismatch' in v.validate(w,a)['outcome'] or v.validate(w,a)['problems']
def test_bool_type_mutation(tmp_path):
 def m(x):x['patch_pins']['total']=True
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_availability_boundary(tmp_path):
 def m(x):x['independent_recheck']['lean_std_unknown_scan']='verified'
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_pinlist_removed_file(tmp_path):
 w,a=build(tmp_path);(w/'evidence/readiness-evidence-recheck/patch-index.json').unlink();assert v.validate(w,a)['problems']
def test_duplicate_key_rejected(tmp_path):
 w,a=build(tmp_path);(w/'metrics/readiness-evidence-recheck/v0.json').write_text('{"schema":1,"schema":2}');assert v.validate(w,a)['problems']
def test_doc_table_row_mismatch_detected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/readiness-evidence-recheck/producer-docs/mumei/2026-12-06-machine-tv-array-memory-go-no-go.md';s=p.read_text().replace('`44cce814b77df6eef12cbb9139bc912236f3e7b813abb46356116a2f92dfb9cf` | 13486','`44cce814b77df6eef12cbb9139bc912236f3e7b813abb46356116a2f92dfb9cf` | 13485');p.write_text(s);assert v.validate(w,a)['problems']
def test_replay_hash_must_be_in_replay_doc(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/readiness-evidence-recheck/producer-docs/mumei/2026-12-06-machine-tv-real-byte-decode-replay.md';p.write_text(p.read_text().replace('338a1a8579538dcec2a2ca31eed5f17dd8f51ff8dc76b3b4868d89b61c2121f7',''));assert v.validate(w,a)['problems']
def test_consumer_pinlist_complete():
 root=ROOT/'evidence/readiness-evidence-recheck';actual={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p.name!='CONSUMER_PINLIST.sha256'};listed={x.split(maxsplit=2)[2] for x in (root/'CONSUMER_PINLIST.sha256').read_text().splitlines()};assert actual==listed
