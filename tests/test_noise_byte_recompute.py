import json,shutil
from pathlib import Path
import scripts.validate_noise_byte_recompute as v
ROOT=Path(__file__).resolve().parents[1]
def build(tmp_path,mutate=None):
 w=tmp_path/'repo';shutil.copytree(ROOT/'evidence/noise-byte-recompute',w/'evidence/noise-byte-recompute');x=json.loads((ROOT/'metrics/noise-byte-recompute/v0.json').read_text())
 if mutate:mutate(x)
 o=w/'metrics/noise-byte-recompute';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x,sort_keys=True));return w,o/'v0.json'
def test_valid():x=v.validate(ROOT,ROOT/'metrics/noise-byte-recompute/v0.json');assert x['outcome']=='verified'
def test_zero_transition():x=v.validate(ROOT,ROOT/'metrics/noise-byte-recompute/v0.json');assert x['inventory']['post_zero_transition'] is True
def test_type_table():x=v.validate(ROOT,ROOT/'metrics/noise-byte-recompute/v0.json');assert x['inventory']['type_table'] is True
def test_adoption_table():x=v.validate(ROOT,ROOT/'metrics/noise-byte-recompute/v0.json');assert x['inventory']['adoption_table'] is True and x['inventory']['key_rows']==6
def test_type_count_mutation(tmp_path):
 def m(x):x['type_context_row_reduction']['rows']['packaging']['after_rows']=221
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_bool_type_mutation(tmp_path):
 def m(x):x['post_noise_zero_transition']['verified_zero_transition']=1
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_archive_mutation(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/noise-byte-recompute/post-noise-batch-remeasurement.tar.gz';p.write_bytes(p.read_bytes()+b'x');assert v.validate(w,a)['problems']
def test_missing_archive(tmp_path):
 w,a=build(tmp_path);(w/'evidence/noise-byte-recompute/type-context-remeasurement.tar.gz').unlink();assert v.validate(w,a)['problems']
def test_duplicate_key_rejected(tmp_path):
 w,a=build(tmp_path);(w/'metrics/noise-byte-recompute/v0.json').write_text('{"schema":1,"schema":2}');assert v.validate(w,a)['problems']
def test_pinlist_complete():
 r=ROOT/'evidence/noise-byte-recompute';a={str(p.relative_to(r)) for p in r.rglob('*') if p.is_file() and p.name!='CONSUMER_PINLIST.sha256'};l={x.split(maxsplit=2)[2] for x in (r/'CONSUMER_PINLIST.sha256').read_text().splitlines()};assert a==l

def test_duplicate_pinlist_entry_rejected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/noise-byte-recompute/CONSUMER_PINLIST.sha256';first=p.read_text().splitlines()[0];p.write_text(first+'\n'+p.read_text());assert v.validate(w,a)['problems']
