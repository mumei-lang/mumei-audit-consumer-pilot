import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from check_iteration2_validator_regression import check

def test_current_rounds_regression_verified():
 r=check(Path('.')); assert r['outcome']=='verified',r['problems']

def test_all_five_rounds_present():
 r=check(Path('.')); assert sorted(r['rounds'])==[f'round{i}' for i in range(1,6)]

def test_stage_rows_match_fixture():
 m=json.loads(Path('tests/fixtures/iteration2-validator-regression-manifest.json').read_text())
 assert [m['rounds'][f'round{i}']['stage1_rows'] for i in range(1,6)]==[26,20,26,34,31]
 assert [m['rounds'][f'round{i}']['stage3_rows'] for i in range(1,6)]==[26,20,26,34,31]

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
