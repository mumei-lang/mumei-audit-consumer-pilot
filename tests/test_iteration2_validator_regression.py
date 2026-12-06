import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from check_iteration2_validator_regression import check

def test_current_rounds_regression_verified():
 r=check(Path('.')); assert r['outcome']=='verified',r['problems']

def test_all_seven_rounds_present():
 r=check(Path('.')); assert sorted(r['rounds'])==[f'round{i}' for i in range(1,7)]+['round7/naturalistic','round7/protection']

def test_stage_rows_match_fixture():
 m=json.loads(Path('tests/fixtures/iteration2-validator-regression-manifest.json').read_text())
 assert [m['rounds'][f'round{i}']['stage1_rows'] for i in range(1,7)]==[26,20,26,34,31,31]
 assert [m['rounds'][f'round{i}']['stage3_rows'] for i in range(1,7)]==[26,20,26,34,31,31]
 assert m['rounds']['round7/protection']['stage1_rows']==29
 assert m['rounds']['round7/naturalistic']['stage1_rows']==60
 assert m['rounds']['round7/protection']['stage3_reports']==3
 assert m['rounds']['round7/naturalistic']['stage3_reports']==4

def test_round5_stage5_fixture_is_structural_only():
 m=json.loads(Path('tests/fixtures/iteration2-validator-regression-manifest.json').read_text())
 assert 'measurement-replay-stage5-result.json' in m['rounds']['round5']['persisted_verified']
 def walk(x):
  if isinstance(x,dict): return any(k=='classification' or walk(v) for k,v in x.items())
  if isinstance(x,list): return any(walk(v) for v in x)
  return False
 assert not walk(m)

def test_missing_fixture_fails_closed(tmp_path):
 assert check(tmp_path)['outcome']=='not_established'

def test_fixture_schema_mutation_fails(tmp_path):
 src=Path('tests/fixtures/iteration2-validator-regression-manifest.json'); dst=tmp_path/'fixture.json'; d=json.loads(src.read_text()); d['schema']='bad'; dst.write_text(json.dumps(d)); assert check(Path('.'),dst)['outcome']=='not_established'

def test_row_count_mutation_fails(tmp_path):
 src=Path('tests/fixtures/iteration2-validator-regression-manifest.json'); dst=tmp_path/'fixture.json'; d=json.loads(src.read_text()); d['rounds']['round4']['stage1_rows']=33; dst.write_text(json.dumps(d)); assert check(Path('.'),dst)['outcome']=='not_established'

def test_boundary_present():
 assert 'never correctness' in check(Path('.'))['boundary']


def test_round7_lane_entries_execute_verified():
 r=check(Path('.'))
 assert r['rounds']['round7/protection']['stage1']=='verified'
 assert r['rounds']['round7/protection']['stage3']=='verified'
 assert r['rounds']['round7/naturalistic']['stage1']=='verified'
 assert r['rounds']['round7/naturalistic']['stage3']=='verified'

def test_round7_report_count_mutation_fails(tmp_path):
 src=Path('tests/fixtures/iteration2-validator-regression-manifest.json'); dst=tmp_path/'fixture.json'; d=json.loads(src.read_text()); d['rounds']['round7/protection']['stage3_reports']=4; dst.write_text(json.dumps(d)); assert check(Path('.'),dst)['outcome']=='not_established'

def test_round7_row_count_mutation_fails(tmp_path):
 src=Path('tests/fixtures/iteration2-validator-regression-manifest.json'); dst=tmp_path/'fixture.json'; d=json.loads(src.read_text()); d['rounds']['round7/naturalistic']['stage1_rows']=59; dst.write_text(json.dumps(d)); assert check(Path('.'),dst)['outcome']=='not_established'


def test_round7_stage5_entries_execute_verified():
 r=check(Path('.'))
 assert r['rounds']['round7/protection']['stage5']=='verified'
 assert r['rounds']['round7/naturalistic']['stage5']=='verified'

def test_round7_stage5_row_count_mutation_fails(tmp_path):
 src=Path('tests/fixtures/iteration2-validator-regression-manifest.json'); dst=tmp_path/'fixture.json'; d=json.loads(src.read_text()); d['rounds']['round7/protection']['stage5_rows']=30; dst.write_text(json.dumps(d)); assert check(Path('.'),dst)['outcome']=='not_established'

def test_round7_shared_report_present_and_digest_pinned():
 import hashlib
 report=Path('evidence/iteration2-real-bundles/round7/round7-measurement-report.md')
 assert report.is_file()
 digest=hashlib.sha256(report.read_bytes()).hexdigest()
 for lane in ['protection','naturalistic']:
  pin=json.loads((Path('evidence/iteration2-real-bundles/round7')/lane/'consumer_verification/round3-measurement-report-source.json').read_text())
  assert pin['file_sha256']==digest and pin['byte_count']==report.stat().st_size
