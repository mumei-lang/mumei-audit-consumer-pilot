import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import validate_noise_remeasurement_recheck as v
ROOT=Path(__file__).resolve().parents[1];ART=ROOT/'metrics/noise-remeasurement-recheck/v0.json'
def test_verified():assert v.validate(ROOT,ART)['outcome']=='verified'
def metric():
 import copy
 return copy.deepcopy(json.loads(ART.read_text()))
def write(tmp,x):
 p=tmp/'x.json';p.write_text(json.dumps(x,sort_keys=True));return p
def bad(tmp,mut):
 x=metric();mut(x);return v.validate(ROOT,write(tmp,x))['outcome']=='not_established'
def test_availability_mutation(tmp_path):assert bad(tmp_path,lambda x:x['artifact_availability'].__setitem__('raw_audit_bytes_independent_consumer_access','available'))
def test_recheck_mutation(tmp_path):assert bad(tmp_path,lambda x:x['independent_recheck'].__setitem__('type_context_row_reduction','verified'))
def test_doc_count_mutation(tmp_path):assert bad(tmp_path,lambda x:x['documented_evidence_surface']['target_rows'].__setitem__('post_noise_targets',4))
def test_required_evidence_mutation(tmp_path):assert bad(tmp_path,lambda x:x['required_evidence' if False else 'required_producer_evidence'].pop())
def test_bool_count_type_mutation(tmp_path):assert bad(tmp_path,lambda x:x['artifact_availability'].__setitem__('committed_audit_json_files',False))
def test_duplicate_key_rejected(tmp_path):
 p=tmp_path/'d.json';p.write_text('{"a":1,"a":2}');assert v.validate(ROOT,p)['outcome']=='not_established'
def test_inventory():
 r=v.validate(ROOT,ART);assert r['inventory']['producer_docs']==3;assert r['inventory']['raw_bytes_available'] is False;assert r['inventory']['not_established_rechecks']==3
def test_boundary():
 x=json.loads(ART.read_text());assert 'never correctness' in x['boundary'] and 'false-alarm-zero' in x['boundary']

def test_duplicate_pinlist_entry_rejected(tmp_path):
 import shutil
 w=tmp_path/'repo';shutil.copytree(ROOT/'evidence/noise-remeasurement-recheck',w/'evidence/noise-remeasurement-recheck');p=w/'evidence/noise-remeasurement-recheck/CONSUMER_PINLIST.sha256';first=p.read_text().splitlines()[0];p.write_text(first+'\n'+p.read_text());assert v.validate(w,ART)['outcome']=='not_established'
