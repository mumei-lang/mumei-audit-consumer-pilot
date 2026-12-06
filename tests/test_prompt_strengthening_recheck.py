import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import validate_prompt_strengthening_recheck as v
ROOT=Path(__file__).resolve().parents[1];ART=ROOT/'metrics/prompt-strengthening-recheck/v0.json'
def test_verified():assert v.validate(ROOT,ART)['outcome']=='verified'
def metric():
 import copy
 return copy.deepcopy(json.loads(ART.read_text()))
def write(tmp,x):
 p=tmp/'x.json';p.write_text(json.dumps(x,sort_keys=True));return p
def bad(tmp,mut):
 x=metric();mut(x);r=v.validate(ROOT,write(tmp,x));return r['outcome']=='not_established'
def test_single_mutation(tmp_path):assert bad(tmp_path,lambda x:x['single_round']['canonical'].__setitem__('false_acceptance',3))
def test_replication_mutation(tmp_path):assert bad(tmp_path,lambda x:x['multiround_replication']['B']['false_acceptance'].__setitem__(0,[9]))
def test_interval_mutation(tmp_path):assert bad(tmp_path,lambda x:x['multiround_replication']['paired'].__setitem__('bootstrap_percentile_interval_python_random_seed0',[1.2,2.6]))
def test_inconsistency_mutation(tmp_path):assert bad(tmp_path,lambda x:x['producer_report_consistency']['first_run'].__setitem__('B_false_acceptance',True))
def test_digest_count_mutation(tmp_path):assert bad(tmp_path,lambda x:x['digest_pins'].__setitem__('total',22))
def test_duplicate_key_rejected(tmp_path):
 p=tmp_path/'d.json';p.write_text('{"a":1,"a":2}');assert v.validate(ROOT,p)['outcome']=='not_established'
def test_inventory():
 r=v.validate(ROOT,ART);assert r['inventory']['digest_pins']==[23,23];assert r['inventory']['replication_B_values_match'] is True;assert r['inventory']['first_run_B_values_match'] is False;assert r['inventory']['inconsistencies']==2
def test_recorded_inconsistency_exact():
 x=json.loads(ART.read_text());assert '3/71' in x['notable_inconsistencies']['first_run_round1_armB_false_acceptance'];assert 'not independently byte-verifiable' in x['notable_inconsistencies']['baseline_evidence_surviving_false_acceptance']
