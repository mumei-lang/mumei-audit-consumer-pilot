import json,shutil
from pathlib import Path
import scripts.validate_go_loop_deferred_close_recheck as v
ROOT=Path(__file__).resolve().parents[1]
def build(tmp_path,mutate=None):
 w=tmp_path/'repo';shutil.copytree(ROOT/'evidence/go-loop-deferred-close-recheck',w/'evidence/go-loop-deferred-close-recheck');x=json.loads((ROOT/'metrics/go-loop-deferred-close-recheck/v0.json').read_text())
 if mutate:mutate(x)
 o=w/'metrics/go-loop-deferred-close-recheck';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x,sort_keys=True));return w,o/'v0.json'
def test_valid():assert v.validate(ROOT,ROOT/'metrics/go-loop-deferred-close-recheck/v0.json')['outcome']=='verified'
def test_table():assert v.validate(ROOT,ROOT/'metrics/go-loop-deferred-close-recheck/v0.json')['inventory']['table_match'] is True
def test_internal_manifest():x=v.validate(ROOT,ROOT/'metrics/go-loop-deferred-close-recheck/v0.json');assert x['inventory']['internal_entries']==50 and x['inventory']['internal_mismatches']==[]
def test_count_mutation(tmp_path):
 def m(x):x['rows']['packaging']['after_rows']=192
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_bool_type_mutation(tmp_path):
 def m(x):x['inventory']['table_match']=1
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_archive_mutation(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/go-loop-deferred-close-recheck/go-loop-deferred-close-remeasurement.tar.gz';p.write_bytes(p.read_bytes()+b'x');assert v.validate(w,a)['problems']
def test_missing_archive(tmp_path):
 w,a=build(tmp_path);(w/'evidence/go-loop-deferred-close-recheck/go-loop-deferred-close-remeasurement.tar.gz').unlink();assert v.validate(w,a)['problems']
def test_duplicate_key_rejected(tmp_path):
 w,a=build(tmp_path);(w/'metrics/go-loop-deferred-close-recheck/v0.json').write_text('{"schema":1,"schema":2}');assert v.validate(w,a)['problems']
def test_binary_evidence_rule():assert 'evidence/** binary' in (ROOT/'.gitattributes').read_text().splitlines()
def test_pinlist_complete():
 r=ROOT/'evidence/go-loop-deferred-close-recheck';a={str(p.relative_to(r)) for p in r.rglob('*') if p.is_file() and p.name not in {'CONSUMER_PINLIST.sha256','.gitattributes'}};l={x.split(maxsplit=2)[2] for x in (r/'CONSUMER_PINLIST.sha256').read_text().splitlines()};assert a==l

def test_duplicate_pinlist_entry_rejected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/go-loop-deferred-close-recheck/CONSUMER_PINLIST.sha256';first=p.read_text().splitlines()[0];p.write_text(first+'\n'+p.read_text());assert v.validate(w,a)['problems']

def test_no_delta_rows():
 x=json.loads((ROOT/'metrics/go-loop-deferred-close-recheck/v0.json').read_text());assert all(x['rows'][t]['before_rows']==x['rows'][t]['after_rows'] and x['rows'][t]['audit_bytes_equal'] and x['rows'][t]['added_fingerprints']==0 and x['rows'][t]['removed_fingerprints']==0 for t in x['rows'])
def test_audit_byte_equality_mutation(tmp_path):
 def m(x):x['rows']['urllib3']['audit_bytes_equal']=False
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
