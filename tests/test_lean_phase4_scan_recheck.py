import json,shutil
from pathlib import Path
import scripts.validate_lean_phase4_scan_recheck as v
ROOT=Path(__file__).resolve().parents[1]
def build(tmp_path,mutate=None):
 w=tmp_path/'repo';shutil.copytree(ROOT/'evidence/lean-phase4-scan-recheck',w/'evidence/lean-phase4-scan-recheck');x=json.loads((ROOT/'metrics/lean-phase4-scan-recheck/v0.json').read_text())
 if mutate:mutate(x)
 o=w/'metrics/lean-phase4-scan-recheck';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x,sort_keys=True));return w,o/'v0.json'
def test_valid():x=v.validate(ROOT,ROOT/'metrics/lean-phase4-scan-recheck/v0.json');assert x['outcome']=='verified'
def test_scan_inventory():x=v.validate(ROOT,ROOT/'metrics/lean-phase4-scan-recheck/v0.json');assert x['inventory']['scan_modules']==59 and x['inventory']['scan_atoms']==356
def test_scan_statuses():x=v.validate(ROOT,ROOT/'metrics/lean-phase4-scan-recheck/v0.json');assert (x['inventory']['scan_verified'],x['inventory']['scan_unknown'],x['inventory']['scan_skipped'])==(350,3,3)
def test_axiom_audit():x=v.validate(ROOT,ROOT/'metrics/lean-phase4-scan-recheck/v0.json');assert x['inventory']['live_axioms_exact'] is True and x['inventory']['negative_control_exact'] is True
def test_count_mutation(tmp_path):
 def m(x):x['scan_totals']['statuses']['verified']=349
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_bool_type_mutation(tmp_path):
 def m(x):x['scan_totals']['manifest_totals_match']=1
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_archive_mutation(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/lean-phase4-scan-recheck/phase4-std-scan.tar.gz';p.write_bytes(p.read_bytes()+b'x');assert v.validate(w,a)['problems']
def test_missing_archive(tmp_path):
 w,a=build(tmp_path);(w/'evidence/lean-phase4-scan-recheck/phase4-std-scan.tar.gz').unlink();assert v.validate(w,a)['problems']
def test_duplicate_key_rejected(tmp_path):
 w,a=build(tmp_path);(w/'metrics/lean-phase4-scan-recheck/v0.json').write_text('{"schema":1,"schema":2}');assert v.validate(w,a)['problems']
def test_pinlist_complete():
 r=ROOT/'evidence/lean-phase4-scan-recheck';a={str(p.relative_to(r)) for p in r.rglob('*') if p.is_file() and p.name!='CONSUMER_PINLIST.sha256'};l={x.split(maxsplit=2)[2] for x in (r/'CONSUMER_PINLIST.sha256').read_text().splitlines()};assert a==l

def test_duplicate_pinlist_entry_rejected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/lean-phase4-scan-recheck/CONSUMER_PINLIST.sha256';first=p.read_text().splitlines()[0];p.write_text(first+'\n'+p.read_text());assert v.validate(w,a)['problems']
