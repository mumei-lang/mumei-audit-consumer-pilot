import json
from pathlib import Path
from scripts.check_ci_lane_coverage import coverage

def test_current_repo_lane_coverage_verified():
 r=coverage(Path('.')); assert r['outcome']=='verified',r['problems']

def test_all_current_tests_covered():
 r=coverage(Path('.')); assert not any('tests missing' in p for p in r['problems'])

def test_all_current_validators_covered():
 r=coverage(Path('.')); assert not any('validators missing' in p for p in r['problems'])

def test_detects_missing_test(tmp_path):
 (tmp_path/'tests').mkdir(); (tmp_path/'scripts').mkdir(); (tmp_path/'.github/workflows').mkdir(parents=True)
 (tmp_path/'tests/test_x.py').write_text('')
 (tmp_path/'.github/workflows/ci.yml').write_text('python3 -m pytest tests/test_other.py -q\n')
 assert coverage(tmp_path)['outcome']=='not_established'

def test_broad_tests_invocation_covers(tmp_path):
 (tmp_path/'tests').mkdir(); (tmp_path/'scripts').mkdir(); (tmp_path/'.github/workflows').mkdir(parents=True)
 (tmp_path/'tests/test_x.py').write_text('')
 (tmp_path/'.github/workflows/ci.yml').write_text('python3 -m pytest tests -q\n')
 r=coverage(tmp_path); assert not any('tests missing' in p for p in r['problems'])

def test_detects_uncovered_validator(tmp_path):
 (tmp_path/'tests').mkdir(); (tmp_path/'scripts').mkdir(); (tmp_path/'.github/workflows').mkdir(parents=True)
 (tmp_path/'scripts/validate_z.py').write_text('')
 (tmp_path/'.github/workflows/ci.yml').write_text('python3 -m pytest tests -q\n')
 assert 'validate_z.py' in coverage(tmp_path)['problems'][0]

def test_output_boundary():
 assert coverage(Path('.'))['boundary'].startswith('CI lane coverage only')
