import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import validate_lane_c_round2_recheck as v
ROOT=Path(__file__).resolve().parents[1];ART=ROOT/'metrics/lane-c-round2-recheck/v0.json'
def test_verified():assert v.validate(ROOT,ART)['outcome']=='verified'
def metric():
 import copy
 return copy.deepcopy(json.loads(ART.read_text()))
def write(tmp,x):
 p=tmp/'x.json';p.write_text(json.dumps(x,sort_keys=True));return p
def mismatch(tmp,mut):
 x=metric();mut(x);r=v.validate(ROOT,write(tmp,x));return r['outcome']=='not_established' and 'independent recomputation mismatch' in r['problems']
def test_detected_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['cohorts']['B_round2'].__setitem__('detected',44))
def test_baseline_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['cohorts']['B_baseline'].__setitem__('total',170))
def test_completion_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['completion'].__setitem__('attempts_total',22))
def test_exact_ids_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['round1_round2_exact_detected_ids'].__setitem__('cohort_C_all_exact',False))
def test_manifest_count_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['source'].__setitem__('manifest_entries',159))
def test_report_check_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['analysis_doc'].__setitem__('headline_values',False))
def test_duplicate_key_rejected(tmp_path):
 p=tmp_path/'dup.json';p.write_text('{"schema":1,"schema":2}')
 assert v.validate(ROOT,p)['outcome']=='not_established'
def test_inventory_values():
 r=v.validate(ROOT,ART);assert r['inventory']['specimens']==21;assert r['inventory']['attempts_total']==21;assert r['inventory']['B_round2']==[45,171];assert r['inventory']['B_baseline']==[12,171];assert r['inventory']['exact_ids_cohort_C'] is True
def test_source_key_hygiene():
 x=json.loads(ART.read_text());assert x['source']['mumei_agent_commit']=='3aae5c059e071ebd8c5683e19e7880d284524067';assert x['source']['evidence_inputs']==37
def test_boundary_present():
 x=json.loads(ART.read_text());assert 'never measurement truth' in x['boundary'] and 'productivity' in x['boundary']
