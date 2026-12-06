import json
from pathlib import Path
from scripts.validate_golden_path_crosscheck import validate
R=Path(__file__).resolve().parents[1];M=R/'fixtures/t7-golden-path-crosscheck/v0.json'
def test_committed():
 x=validate(R,M);assert x['outcome']=='verified',x;assert x['inventory']['criteria_checked']==7
def var(tmp_path,fn):
 d=json.loads(M.read_text());fn(d);p=tmp_path/'x.json';p.write_text(json.dumps(d));return validate(R,p)
def test_exact_keys(tmp_path):assert var(tmp_path,lambda d:d.update(extra=1))['outcome']=='not_established'
def test_reference_mutation(tmp_path):assert var(tmp_path,lambda d:d.update(source_fixture='fixtures/t7-golden-path/v0.json'))['outcome']=='not_established'
def test_decision_path_mutation(tmp_path):assert var(tmp_path,lambda d:d.update(decision_record='raw/noise-gate-inputs.json'))['outcome']=='not_established'
def test_boundary(tmp_path):assert var(tmp_path,lambda d:d.update(boundary='x'))['outcome']=='not_established'
def test_unsafe_path(tmp_path):assert var(tmp_path,lambda d:d.update(evidence_root='../evidence'))['outcome']=='not_established'
