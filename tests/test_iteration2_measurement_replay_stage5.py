import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import replay_iteration2_measurement_stage5 as s

ROOT=Path(__file__).resolve().parents[1]; B=ROOT/'evidence/iteration2-real-bundles/round3'; R=B/'consumer_verification/round3-measurement-report.md'
def cp(tmp_path):
 d=tmp_path/'b';shutil.copytree(B,d);return d
def run(b,r=R):return s.replay_stage5(b,r)
def test_positive():
 x,c=run(B);assert c==0 and x['outcome']=='verified' and x['rows_recomputed']==26 and x['problems']==[]
def test_persisted():
 x=json.loads((B/'consumer_verification/measurement-replay-stage5-result.json').read_text());assert x['outcome']=='verified' and x['problems']==[]
def test_distribution_count_mutation(tmp_path):
 b=cp(tmp_path);p=b/'consumer_verification/round3-measurement-report.md';t=p.read_text();p.write_text(t.replace('| training | 9 |','| training | 8 |',1));x,c=run(b,p);assert c==1 and any('rows measured mismatch' in z for z in x['problems'])
def test_identifier_mutation(tmp_path):
 b=cp(tmp_path);p=b/'consumer_verification/round3-measurement-report.md';t=p.read_text();p.write_text(t.replace('PY05-D01 run1/2/3','PY05-D01 run1/2',1));x,c=run(b,p);assert c==1 and any('row identifiers mismatch' in z for z in x['problems'])
def test_row_classification_mutation(tmp_path):
 b=cp(tmp_path);p=b/'report.training.json';d=json.loads(p.read_text());d['rows'][0]['classification']='not_established';p.write_text(json.dumps(d,sort_keys=True));_x,c=run(b);assert c==1
def test_refusal_prose_mutation(tmp_path):
 b=cp(tmp_path);p=b/'consumer_verification/round3-measurement-report.md';t=p.read_text();p.write_text(t.replace('GO03-D06 run3','GO03-D06 run2',1));x,c=run(b,p);assert c==1 and any('refused row prose' in z for z in x['problems'])
def test_retention_count_mutation(tmp_path):
 b=cp(tmp_path);p=b/'consumer_verification/round3-measurement-report.md';t=p.read_text();p.write_text(t.replace('retained 23 / excluded 2','retained 22 / excluded 2',1));x,c=run(b,p);assert c==1 and any('retention prose counts' in z for z in x['problems'])
def test_report_copy_digest_mutation(tmp_path):
 b=cp(tmp_path);p=b/'consumer_verification/round3-measurement-report-source.json';d=json.loads(p.read_text());d['file_sha256']='0'*64;p.write_text(json.dumps(d));x,c=run(b);assert c==1 and any('digest/byte-count' in z for z in x['problems'])
def test_registration():assert 'tests/test_iteration2_measurement_replay_stage5.py' in (ROOT/'.github/workflows/consumer-semantics.yml').read_text()
def test_missing_report_copy_fails_closed(tmp_path):
 b=cp(tmp_path);(b/'consumer_verification/round3-measurement-report.md').unlink();x,c=run(b,b/'consumer_verification/round3-measurement-report.md');assert c==1 and any('report copy unreadable' in z for z in x['problems'])
def test_missing_source_pin_fails_closed(tmp_path):
 b=cp(tmp_path);(b/'consumer_verification/round3-measurement-report-source.json').unlink();x,c=run(b,b/'consumer_verification/round3-measurement-report.md');assert c==1 and any('source pin unreadable' in z for z in x['problems'])
def test_malformed_source_pin_shape_fails_closed(tmp_path):
 b=cp(tmp_path);(b/'consumer_verification/round3-measurement-report-source.json').write_text('[]');x,c=run(b,b/'consumer_verification/round3-measurement-report.md');assert c==1 and any('object required' in z for z in x['problems'])
def test_invalid_utf8_report_fails_closed(tmp_path):
 b=cp(tmp_path);p=b/'consumer_verification/round3-measurement-report.md';p.write_bytes(b'\xff');x,c=run(b,p);assert c==1 and any('not valid UTF-8' in z for z in x['problems'])

def test_round7_lane_section_selection():
 text='''### protection lane\nRefused rows: PY05-D01 run2/4 — all verbatim-FAIL\n\n| cohort | rows measured | correct_behavior_retained | false_acceptance_resolution | not_resolved | not_established | regression | generation_refused |\n| training | 1 | 0 | 1 | 0 | 0 | 0 | 2 |\n\n### naturalistic lane\nRefused rows: PY05-D01 run3/5 — all verbatim-FAIL\n\n| cohort | rows measured | correct_behavior_retained | false_acceptance_resolution | not_resolved | not_established | regression | generation_refused |\n| training | 2 | 0 | 2 | 0 | 0 | 0 | 3 |\n\n## Witness retention\n'''
 protection=s.lane_section(text,'protection')
 naturalistic=s.lane_section(text,'naturalistic')
 assert 'PY05-D01 run2/4' in protection and 'PY05-D01 run3/5' not in protection
 assert 'PY05-D01 run3/5' in naturalistic and 'PY05-D01 run2/4' not in naturalistic

def test_round7_missing_lane_section_fail_closed():
 assert s.lane_section('### naturalistic lane\nx','protection') is None

def test_round7_lane_retention_prose_regex_shape():
 import re
 text='''## Witness retention\n\n- protection lane: retained 24 / excluded 5 (TS03-D09 run1/2/3/4/5 — witness\n  outside the retention window) /
  unknown 0\n- naturalistic lane: retained 55 / excluded 5 (same) / unknown 1\n'''
 wm=re.search(r'-\s*'+re.escape('protection')+r' lane:\s*retained (\d+) / excluded (\d+).*?/\s*unknown (\d+)',text,re.DOTALL)
 assert wm and wm.groups()==('24','5','0')

def test_report_source_pin_single_generic_fallback(tmp_path):
 cv=tmp_path/'consumer_verification';cv.mkdir();pin=cv/'round7-measurement-report-source.json';pin.write_text('{}')
 assert s.report_source_pin_path(tmp_path)==pin

def test_report_source_pin_ambiguous_fails_closed(tmp_path):
 cv=tmp_path/'consumer_verification';cv.mkdir();(cv/'round3-measurement-report-source.json').write_text('{}');(cv/'round7-measurement-report-source.json').write_text('{}')
 assert s.report_source_pin_path(tmp_path) is None
