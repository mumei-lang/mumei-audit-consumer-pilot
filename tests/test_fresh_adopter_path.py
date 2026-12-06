import json
from pathlib import Path
from scripts.validate_fresh_adopter_path import validate
R=Path(__file__).resolve().parents[1];P=R/'fixtures/t7-fresh-adopter-path/v0.json'
def test_committed():assert validate(R,P)['outcome']=='verified',validate(R,P)
def var(tmp_path,fn):
 d=json.loads(P.read_text());fn(d);p=tmp_path/'p.json';p.write_text(json.dumps(d));return validate(R,p)
def test_exact_keys(tmp_path):assert var(tmp_path,lambda d:d.update(x=1))['outcome']=='not_established'
def test_order(tmp_path):assert var(tmp_path,lambda d:d['required_step_order'].reverse())['outcome']=='not_established'
def test_missing_deviation(tmp_path):assert var(tmp_path,lambda d:d['prohibited_deviations'].pop())['outcome']=='not_established'
def test_requirement_false(tmp_path):assert var(tmp_path,lambda d:d['clean_requirements'].update(friction_log_empty=False))['outcome']=='not_established'
def test_bad_mode(tmp_path):assert var(tmp_path,lambda d:d.update(path_mode='clean'))['outcome']=='not_established'
def test_bad_compat(tmp_path):assert var(tmp_path,lambda d:d['source_compatibility_expectation'].update(cleanliness='clean'))['outcome']=='not_established'
def test_boundary(tmp_path):assert var(tmp_path,lambda d:d.update(boundary='x'))['outcome']=='not_established'
