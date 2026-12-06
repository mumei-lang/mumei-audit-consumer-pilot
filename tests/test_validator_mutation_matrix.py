import json
from pathlib import Path
from scripts.validate_validator_mutation_matrix import validate
R=Path(__file__).resolve().parents[1];M=R/'metrics/validator-mutation-matrix/v0.json'
def test_committed():assert validate(R,M)['outcome']=='verified',validate(R,M)
def var(tmp_path,fn):
 d=json.loads(M.read_text());fn(d);p=tmp_path/'m.json';p.write_text(json.dumps(d));return validate(R,p)
def test_exact_keys(tmp_path):assert var(tmp_path,lambda d:d.update(x=1))['outcome']=='not_established'
def test_stage4_hidden_coverage_rejected(tmp_path):assert var(tmp_path,lambda d:d['entries'][4].update(coverage_state='covered'))['outcome']=='not_established'
def test_uncovered_summary_rejected(tmp_path):assert var(tmp_path,lambda d:d['summary'].update(uncovered=1))['outcome']=='not_established'
def test_count_inflation_rejected(tmp_path):assert var(tmp_path,lambda d:d['entries'][1].update(mutation_test_count=999))['outcome']=='not_established'
def test_boundary_rejected(tmp_path):assert var(tmp_path,lambda d:d.update(boundary='x'))['outcome']=='not_established'
