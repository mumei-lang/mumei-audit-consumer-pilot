import json,shutil
from pathlib import Path
import scripts.validate_lane_c_round4_recheck as v
ROOT=Path(__file__).resolve().parents[1];ART=ROOT/'metrics/lane-c-round4-recheck/v0.json'
def metric():return json.loads(ART.read_text())
def write(tmp,x):
 p=tmp/'x.json';p.write_text(json.dumps(x,sort_keys=True));return p
def mismatch(tmp,mut):
 x=metric();mut(x);r=v.validate(ROOT,write(tmp,x));return r['outcome']=='not_established' and 'independent recomputation mismatch' in r['problems']
def build(tmp_path,mutate_metric=None):
 w=tmp_path/'repo';shutil.copytree(ROOT/'evidence/lane-c-round4-recheck',w/'evidence/lane-c-round4-recheck');x=metric()
 if mutate_metric:mutate_metric(x)
 o=w/'metrics/lane-c-round4-recheck';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x,sort_keys=True));return w,o/'v0.json'
def test_valid():assert v.validate(ROOT,ART)['outcome']=='verified'
def test_inventory_values():
 r=v.validate(ROOT,ART);assert r['inventory']['specimens']==21;assert r['inventory']['attempts_total']==21;assert r['inventory']['R_round2']==[45,176];assert r['inventory']['R_round4']==[43,176];assert r['inventory']['audit_reports_with_llm_calls']==37
def test_preflight_boundary_preserved():
 x=metric();assert x['preflight_http200']=='producer_reported_not_independently_byte_established'
def test_cohort_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['cohorts']['R_round4'].__setitem__('detected',42))
def test_baseline_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['cohorts']['B_baseline'].__setitem__('total',170))
def test_completion_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['completion'].__setitem__('total_llm_calls',168))
def test_extraction_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['extraction']['combined'].__setitem__('spec_extraction_gaps',43))
def test_false_alarm_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['false_alarm_accounting']['unfiltered_noncode_finding_count'].__setitem__('R',425))
def test_detected_ids_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['detected_id_comparison_round2_round4'].__setitem__('same_id_specimens',15))
def test_planted_finding_counts_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['planted_finding_counts'].__setitem__('total',430))
def test_summary_rows_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['summary_rows'].__setitem__('exact',False))
def test_operator_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['operator_rule'].__setitem__('created_before_run',False))
def test_analysis_doc_mutation(tmp_path):assert mismatch(tmp_path,lambda x:x['analysis_doc'].__setitem__('temperature_confound_disclosed',False))
def test_missing_patch_fails(tmp_path):
 w,a=build(tmp_path);(w/'evidence/lane-c-round4-recheck/demo-792.patch').unlink();assert v.validate(w,a)['problems']
def test_patch_mutation_fails(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/lane-c-round4-recheck/demo-792.patch';p.write_bytes(p.read_bytes()+b'x');assert v.validate(w,a)['problems']
def test_core_report_mutation_fails(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/lane-c-round4-recheck/producer/core/2026-12-06-lane-c-round4-remeasurement.md';p.write_bytes(p.read_bytes()+b' ');assert v.validate(w,a)['problems']
def test_duplicate_key_rejected(tmp_path):
 p=tmp_path/'dup.json';p.write_text('{"schema":1,"schema":2}');assert v.validate(ROOT,p)['outcome']=='not_established'
def test_round4_coverage_mutation(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/lane-c-round4-recheck/producer/coverage-round4/specimens/go/go-01-inventory-api/coverage.json';p.write_bytes(p.read_bytes()+b' ');assert v.validate(w,a)['problems']
def test_comparison_input_mutation(tmp_path):
 w,a=build(tmp_path);inputs=list((w/'evidence/lane-c-round4-recheck/producer/coverage-inputs/baseline').glob('*.json'));p=inputs[0];p.write_bytes(p.read_bytes()+b' ');assert v.validate(w,a)['problems']
def test_duplicate_pinlist_entry_rejected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/lane-c-round4-recheck/CONSUMER_PINLIST.sha256';first=p.read_text().splitlines()[0];p.write_text(first+'\n'+p.read_text());assert v.validate(w,a)['problems']
def test_binary_evidence_rule():assert 'evidence/** binary' in (ROOT/'.gitattributes').read_text().splitlines()
def test_pinlist_complete():
 r=ROOT/'evidence/lane-c-round4-recheck';a={str(p.relative_to(r)) for p in r.rglob('*') if p.is_file() and p.name not in {'CONSUMER_PINLIST.sha256','.gitattributes'}};l={x.split(maxsplit=2)[2] for x in (r/'CONSUMER_PINLIST.sha256').read_text().splitlines()};assert a==l
