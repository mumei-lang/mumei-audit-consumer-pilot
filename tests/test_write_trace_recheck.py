import json,shutil
from pathlib import Path
import scripts.validate_write_trace_recheck as v
ROOT=Path(__file__).resolve().parents[1]
def build(tmp_path,mutate=None):
 w=tmp_path/'repo';shutil.copytree(ROOT/'evidence/write-trace-recheck',w/'evidence/write-trace-recheck');x=json.loads((ROOT/'metrics/write-trace-recheck/v0.json').read_text())
 if mutate:mutate(x)
 o=w/'metrics/write-trace-recheck';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x,sort_keys=True));return w,o/'v0.json'
def test_valid():assert v.validate(ROOT,ROOT/'metrics/write-trace-recheck/v0.json')['outcome']=='verified'
def test_inventory():x=v.validate(ROOT,ROOT/'metrics/write-trace-recheck/v0.json');assert x['inventory']['checks']==21 and x['inventory']['file_count']==6 and x['inventory']['replay_cases']==14
def test_verdict_distribution():x=json.loads((ROOT/'metrics/write-trace-recheck/v0.json').read_text());assert x['inventory']['verdict_distribution']=={'Err(OutsideBuffer)':3,'Err(ProtectedFrame)':1,'Err(TraceMismatch)':5,'Err(Wrap)':1,'Ok(())':4}
def test_transient_restore():x=json.loads((ROOT/'metrics/write-trace-recheck/v0.json').read_text());assert x['inventory']['transient_restore']=={'outside_unchanged':True,'trace_verdict':'Err(OutsideBuffer)'}
def test_extracted_records():x=json.loads((ROOT/'metrics/write-trace-recheck/v0.json').read_text());assert x['inventory']['extracted_records']==14 and x['checks']['replay_matches_log_records'] is True
def test_mutation(tmp_path):
 def m(x):x['checks']['replay_matches_log_records']=False
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_bool_type_mutation(tmp_path):
 def m(x):x['checks']['artifact_count_3']=1
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_archive_mutation(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/write-trace-recheck/write-trace-evidence.tar.gz';p.write_bytes(p.read_bytes()[:-8]+b'00000000');assert v.validate(w,a)['problems']
def test_missing_archive(tmp_path):
 w,a=build(tmp_path);(w/'evidence/write-trace-recheck/write-trace-evidence.tar.gz').unlink();assert v.validate(w,a)['problems']
def test_duplicate_pinlist_rejected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/write-trace-recheck/CONSUMER_PINLIST.sha256';first=p.read_text().splitlines()[0];p.write_text(first+'\n'+p.read_text());assert v.validate(w,a)['problems']
def test_duplicate_key_rejected(tmp_path):
 w,a=build(tmp_path);(w/'metrics/write-trace-recheck/v0.json').write_text('{"a":1,"a":2}');assert v.validate(w,a)['problems']
def test_binary_evidence_rule():assert 'evidence/** binary' in (ROOT/'.gitattributes').read_text().splitlines()
def test_boundary():assert 'never production store tracing' in json.loads((ROOT/'metrics/write-trace-recheck/v0.json').read_text())['boundary']
