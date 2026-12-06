import json,shutil
from pathlib import Path
import scripts.validate_provider_fail_closed_recheck as v
ROOT=Path(__file__).resolve().parents[1]
def build(tmp_path,mutate=None):
 w=tmp_path/'repo';shutil.copytree(ROOT/'evidence/provider-fail-closed-recheck',w/'evidence/provider-fail-closed-recheck');x=json.loads((ROOT/'metrics/provider-fail-closed-recheck/v0.json').read_text())
 if mutate:mutate(x)
 o=w/'metrics/provider-fail-closed-recheck';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x,sort_keys=True));return w,o/'v0.json'
def test_valid():assert v.validate(ROOT,ROOT/'metrics/provider-fail-closed-recheck/v0.json')['outcome']=='verified'
def test_behavior():assert v.validate(ROOT,ROOT/'metrics/provider-fail-closed-recheck/v0.json')['inventory']['behavior_verified'] is True
def test_counts():x=v.validate(ROOT,ROOT/'metrics/provider-fail-closed-recheck/v0.json');assert x['inventory']['passed_tests']==7 and x['inventory']['artifact_entries']==5
def test_count_mutation(tmp_path):
 def m(x):x['passed_tests'].pop()
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_bool_type_mutation(tmp_path):
 def m(x):x['behavior']['exit_zero']=1
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_stdout_mutation(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/provider-fail-closed-recheck/pytest-stdout.txt';p.write_bytes(p.read_bytes()+b'x');assert v.validate(w,a)['problems']
def test_missing_stderr(tmp_path):
 w,a=build(tmp_path);(w/'evidence/provider-fail-closed-recheck/pytest-stderr.txt').unlink();assert v.validate(w,a)['problems']
def test_duplicate_key_rejected(tmp_path):
 w,a=build(tmp_path);(w/'metrics/provider-fail-closed-recheck/v0.json').write_text('{"schema":1,"schema":2}');assert v.validate(w,a)['problems']
def test_pinlist_complete():
 r=ROOT/'evidence/provider-fail-closed-recheck';a={str(p.relative_to(r)) for p in r.rglob('*') if p.is_file() and p.name!='CONSUMER_PINLIST.sha256'};l={x.split(maxsplit=2)[2] for x in (r/'CONSUMER_PINLIST.sha256').read_text().splitlines()};assert a==l
def test_duplicate_pinlist_entry_rejected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/provider-fail-closed-recheck/CONSUMER_PINLIST.sha256';lines=p.read_text().splitlines();p.write_text(lines[0]+'\n'+p.read_text());assert v.validate(w,a)['problems']
def test_binary_evidence_rule():assert 'evidence/** binary' in (ROOT/'.gitattributes').read_text().splitlines()
