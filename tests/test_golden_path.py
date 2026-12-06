import json
from pathlib import Path
from scripts.validate_golden_path import validate
ROOT=Path(__file__).resolve().parents[1];G=ROOT/'fixtures/t7-golden-path/v0.json'
def test_committed():assert validate(ROOT,G)['outcome']=='verified',validate(ROOT,G)
def variant(tmp_path,fn):
 d=json.loads(G.read_text());fn(d);p=tmp_path/'g.json';p.write_text(json.dumps(d));return validate(ROOT,p)
def test_exact_keys(tmp_path):assert any('exact keys' in x for x in variant(tmp_path,lambda d:d.update(x=1))['problems'])
def test_order_enforced(tmp_path):assert any('sequence mismatch' in x for x in variant(tmp_path,lambda d:d['step_order'].reverse())['problems'])
def test_steps_sequence_enforced(tmp_path):assert any('sequence mismatch' in x for x in variant(tmp_path,lambda d:d['steps'].reverse())['problems'])
def test_unknown_actor(tmp_path):assert any('unknown actor' in x for x in variant(tmp_path,lambda d:d['steps'][0].update(actor='producer'))['problems'])
def test_self_dependency(tmp_path):assert any('self dependency' in x for x in variant(tmp_path,lambda d:d['steps'][0]['required_inputs'].append('pre_register'))['problems'])
def test_forward_dependency(tmp_path):assert any('dependency must precede' in x for x in variant(tmp_path,lambda d:d['steps'][0]['required_inputs'].append('validate_closeout'))['problems'])
def test_unsafe_record(tmp_path):assert any('unsafe expected record' in x for x in variant(tmp_path,lambda d:d['steps'][0].update(expected_records=['../x']))['problems'])
def test_weak_failure_rule(tmp_path):assert any('failure_rule' in x for x in variant(tmp_path,lambda d:d['steps'][0].update(failure_rule='warn'))['problems'])
def test_boundary_required(tmp_path):assert any('boundary insufficient' in x for x in variant(tmp_path,lambda d:d.update(boundary='x'))['problems'])
def test_duplicate_json(tmp_path):
 p=tmp_path/'g.json';p.write_text('{"schema":"x","schema":"x"}');assert validate(ROOT,p)['outcome']=='not_established'
