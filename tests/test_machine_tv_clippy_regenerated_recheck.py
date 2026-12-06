import json,shutil
from pathlib import Path
import scripts.validate_machine_tv_clippy_regenerated_recheck as v
ROOT=Path(__file__).resolve().parents[1]
def build(tmp_path,mutate=None):
 w=tmp_path/'repo';shutil.copytree(ROOT/'evidence/machine-tv-clippy-regenerated-recheck',w/'evidence/machine-tv-clippy-regenerated-recheck');x=json.loads((ROOT/'metrics/machine-tv-clippy-regenerated-recheck/v0.json').read_text())
 if mutate:mutate(x)
 o=w/'metrics/machine-tv-clippy-regenerated-recheck';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x,sort_keys=True));return w,o/'v0.json'
def test_valid():assert v.validate(ROOT,ROOT/'metrics/machine-tv-clippy-regenerated-recheck/v0.json')['outcome']=='verified'
def test_inventory():x=v.validate(ROOT,ROOT/'metrics/machine-tv-clippy-regenerated-recheck/v0.json');assert (x['inventory']['artifacts'],x['inventory']['original'],x['inventory']['regenerated'])==(34,32,2)
def test_count_mutation(tmp_path):
 def m(x):x['inventory']['artifacts']=32
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_specific_mutation(tmp_path):
 def m(x):x['specific_log_checks']['1701_clippy_full_exit_zero_present']=False
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_bool_type_mutation(tmp_path):
 def m(x):x['specific_log_checks']['1701_clippy_full_finished_present']=1
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_archive_mutation(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/machine-tv-clippy-regenerated-recheck/machine-tv-2026-12-06.tar.gz';p.write_bytes(p.read_bytes()[:-8]+b'00000000');assert v.validate(w,a)['problems']
def test_missing_archive(tmp_path):
 w,a=build(tmp_path);(w/'evidence/machine-tv-clippy-regenerated-recheck/machine-tv-2026-12-06.tar.gz').unlink();assert v.validate(w,a)['problems']
def test_duplicate_key_rejected(tmp_path):
 w,a=build(tmp_path);(w/'metrics/machine-tv-clippy-regenerated-recheck/v0.json').write_text('{"schema":1,"schema":2}');assert v.validate(w,a)['problems']
def test_pinlist_complete():
 r=ROOT/'evidence/machine-tv-clippy-regenerated-recheck';a={str(p.relative_to(r)) for p in r.rglob('*') if p.is_file() and p.name!='CONSUMER_PINLIST.sha256'};l={x.split(maxsplit=2)[2] for x in (r/'CONSUMER_PINLIST.sha256').read_text().splitlines()};assert a==l
def test_binary_evidence_rule():assert 'evidence/** binary' in (ROOT/'.gitattributes').read_text().splitlines()
def test_clippy_prefix_boundary():x=v.validate(ROOT,ROOT/'metrics/machine-tv-clippy-regenerated-recheck/v0.json');assert 'never original-run completion' in x['not_established'][0]

def test_duplicate_pinlist_entry_rejected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/machine-tv-clippy-regenerated-recheck/CONSUMER_PINLIST.sha256';first=p.read_text().splitlines()[0];p.write_text(first+'\n'+p.read_text());assert v.validate(w,a)['problems']
