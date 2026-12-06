import json,shutil
from pathlib import Path
import scripts.validate_lean_live_replay_recheck as v
ROOT=Path(__file__).resolve().parents[1]
def build(tmp_path,mutate=None):
 w=tmp_path/'repo';shutil.copytree(ROOT/'evidence/lean-live-replay-recheck',w/'evidence/lean-live-replay-recheck');x=json.loads((ROOT/'metrics/lean-live-replay-recheck/v0.json').read_text())
 if mutate:mutate(x)
 o=w/'metrics/lean-live-replay-recheck';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x,sort_keys=True));return w,o/'v0.json'
def test_valid():assert v.validate(ROOT,ROOT/'metrics/lean-live-replay-recheck/v0.json')['outcome']=='verified'
def test_inventory():x=v.validate(ROOT,ROOT/'metrics/lean-live-replay-recheck/v0.json');assert x['inventory']=={'checks':16,'sha256sum_rows':20,'file_count':23}
def test_route_counts():x=json.loads((ROOT/'metrics/lean-live-replay-recheck/v0.json').read_text());assert all(x['runs'][r]['summary_counts']==[3,3,3] for r in ['cert_run','bundle_run'])
def test_axioms_exact():x=json.loads((ROOT/'metrics/lean-live-replay-recheck/v0.json').read_text());assert x['runs']['cert_run']['kernel_axioms']['ff_zero_eq_zero']==[] and x['runs']['bundle_run']['kernel_axioms']['ff_mul_add_distributive']==['propext']
def test_mutation(tmp_path):
 def m(x):x['checks']['all_atoms_lean_verified']=False
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_bool_type_mutation(tmp_path):
 def m(x):x['checks']['consumer_audits_pass']=1
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_archive_mutation(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/lean-live-replay-recheck/std-unknown-live-replay.tar.gz';p.write_bytes(p.read_bytes()[:-8]+b'00000000');assert v.validate(w,a)['problems']
def test_missing_archive(tmp_path):
 w,a=build(tmp_path);(w/'evidence/lean-live-replay-recheck/std-unknown-live-replay.tar.gz').unlink();assert v.validate(w,a)['problems']
def test_duplicate_pinlist_rejected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/lean-live-replay-recheck/CONSUMER_PINLIST.sha256';first=p.read_text().splitlines()[0];p.write_text(first+'\n'+p.read_text());assert v.validate(w,a)['problems']
def test_duplicate_key_rejected(tmp_path):
 w,a=build(tmp_path);(w/'metrics/lean-live-replay-recheck/v0.json').write_text('{"a":1,"a":2}');assert v.validate(w,a)['problems']
def test_binary_evidence_rule():assert 'evidence/** binary' in (ROOT/'.gitattributes').read_text().splitlines()
def test_boundary():assert 'never source-semantic preservation' in json.loads((ROOT/'metrics/lean-live-replay-recheck/v0.json').read_text())['boundary']
