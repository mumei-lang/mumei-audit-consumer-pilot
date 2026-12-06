import json,shutil
from pathlib import Path
import scripts.validate_fresh_consumer_recheck as v
ROOT=Path(__file__).resolve().parents[1]
def build(tmp_path,mutate=None):
 w=tmp_path/'repo';shutil.copytree(ROOT/'evidence/fresh-consumer-recheck',w/'evidence/fresh-consumer-recheck');x=json.loads((ROOT/'metrics/fresh-consumer-recheck/v0.json').read_text())
 if mutate:mutate(x)
 o=w/'metrics/fresh-consumer-recheck';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x,sort_keys=True));return w,o/'v0.json'
def test_valid():assert v.validate(ROOT,ROOT/'metrics/fresh-consumer-recheck/v0.json')['outcome']=='verified'
def test_inventory():x=v.validate(ROOT,ROOT/'metrics/fresh-consumer-recheck/v0.json');assert x['inventory']=={'checks':28,'file_count':54,'pin_count':52}
def test_timing():x=json.loads((ROOT/'metrics/fresh-consumer-recheck/v0.json').read_text());assert x['timing']['elapsed_ns']==46957734782 and x['timing']['elapsed_seconds_rounded']==46.958 and x['checks']['target_met'] is True
def test_join():x=json.loads((ROOT/'metrics/fresh-consumer-recheck/v0.json').read_text());assert all(x['checks'][k] for k in ['run_linkage_exact','pr_linkage_exact','jobs_exact','run_search_single_pull_request'])
def test_archive_integrity():x=json.loads((ROOT/'metrics/fresh-consumer-recheck/v0.json').read_text());assert all(x['checks'][k] for k in ['all_capture_pins_match','zip_exact_8_members','zip_matches_downloaded_bytes','artifact_original_digest_consistent'])
def test_measure_script():x=json.loads((ROOT/'metrics/fresh-consumer-recheck/v0.json').read_text());assert x['checks']['measure_script_exact'] is True and x['checks']['measure_digest_in_result_doc'] is True
def test_mutation(tmp_path):
 def m(x):x['checks']['final_timing_exact']=False
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_bool_type_mutation(tmp_path):
 def m(x):x['checks']['checker_exact']=1
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_archive_mutation(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/fresh-consumer-recheck/fresh-consumer-capture.tar.gz';p.write_bytes(p.read_bytes()[:-8]+b'00000000');assert v.validate(w,a)['problems']
def test_missing_archive(tmp_path):
 w,a=build(tmp_path);(w/'evidence/fresh-consumer-recheck/fresh-consumer-capture.tar.gz').unlink();assert v.validate(w,a)['problems']
def test_duplicate_pinlist_rejected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/fresh-consumer-recheck/CONSUMER_PINLIST.sha256';first=p.read_text().splitlines()[0];p.write_text(first+'\n'+p.read_text());assert v.validate(w,a)['problems']
def test_duplicate_key_rejected(tmp_path):
 w,a=build(tmp_path);(w/'metrics/fresh-consumer-recheck/v0.json').write_text('{"a":1,"a":2}');assert v.validate(w,a)['problems']
def test_binary_evidence_rule():assert 'evidence/** binary' in (ROOT/'.gitattributes').read_text().splitlines()
def test_boundary():assert 'never a latency guarantee' in json.loads((ROOT/'metrics/fresh-consumer-recheck/v0.json').read_text())['boundary']
