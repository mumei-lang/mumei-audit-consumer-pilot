import json,shutil
from pathlib import Path
import scripts.validate_precondition_txorigin_recheck as v
ROOT=Path(__file__).resolve().parents[1]
def build(tmp_path,mutate=None):
 w=tmp_path/'repo';shutil.copytree(ROOT/'evidence/precondition-txorigin-recheck',w/'evidence/precondition-txorigin-recheck');x=json.loads((ROOT/'metrics/precondition-txorigin-recheck/v0.json').read_text())
 if mutate:mutate(x)
 o=w/'metrics/precondition-txorigin-recheck';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x,sort_keys=True));return w,o/'v0.json'
def test_valid():assert v.validate(ROOT,ROOT/'metrics/precondition-txorigin-recheck/v0.json')['outcome']=='verified'
def test_table():assert v.validate(ROOT,ROOT/'metrics/precondition-txorigin-recheck/v0.json')['inventory']['table_match'] is True
def test_internal_manifest():x=v.validate(ROOT,ROOT/'metrics/precondition-txorigin-recheck/v0.json');assert x['inventory']['internal_entries']==50 and x['inventory']['internal_mismatches']==[]
def test_count_mutation(tmp_path):
 def m(x):x['rows']['packaging']['after_rows']=191
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_bool_type_mutation(tmp_path):
 def m(x):x['inventory']['table_match']=1
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_archive_mutation(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/precondition-txorigin-recheck/precondition-txorigin-remeasurement.tar.gz';p.write_bytes(p.read_bytes()+b'x');assert v.validate(w,a)['problems']
def test_missing_archive(tmp_path):
 w,a=build(tmp_path);(w/'evidence/precondition-txorigin-recheck/precondition-txorigin-remeasurement.tar.gz').unlink();assert v.validate(w,a)['problems']
def test_duplicate_key_rejected(tmp_path):
 w,a=build(tmp_path);(w/'metrics/precondition-txorigin-recheck/v0.json').write_text('{"schema":1,"schema":2}');assert v.validate(w,a)['problems']
def test_binary_evidence_rule():assert 'evidence/** binary' in (ROOT/'.gitattributes').read_text().splitlines()
def test_pinlist_complete():
 r=ROOT/'evidence/precondition-txorigin-recheck';a={str(p.relative_to(r)) for p in r.rglob('*') if p.is_file() and p.name not in {'CONSUMER_PINLIST.sha256','.gitattributes'}};l={x.split(maxsplit=2)[2] for x in (r/'CONSUMER_PINLIST.sha256').read_text().splitlines()};assert a==l

def test_duplicate_pinlist_entry_rejected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/precondition-txorigin-recheck/CONSUMER_PINLIST.sha256';first=p.read_text().splitlines()[0];p.write_text(first+'\n'+p.read_text());assert v.validate(w,a)['problems']
