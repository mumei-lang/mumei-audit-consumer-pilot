import json
from pathlib import Path
from scripts.validate_machine_tv_instruction_stream_interface import validate
R=Path(__file__).resolve().parents[1];M=R/'evidence/machine-tv-instruction-stream-interface/v0.json'
def test_committed():
 x=validate(R,M);assert x['outcome']=='verified',x;assert x['inventory']=={'producer_artifact_present':False,'producer_stream_state':'not_established'}
def var(tmp_path,fn):
 d=json.loads(M.read_text());fn(d);p=tmp_path/'m.json';p.write_text(json.dumps(d));return validate(R,p)
def test_exact_keys(tmp_path):assert var(tmp_path,lambda d:d.update(extra=1))['outcome']=='not_established'
def test_state_mutation(tmp_path):assert var(tmp_path,lambda d:d['producer_artifact'].update(state='established'))['outcome']=='not_established'
def test_outcome_vocabulary(tmp_path):assert var(tmp_path,lambda d:d['interface_contract'].update(closed_comparison_outcomes=['agree']))['outcome']=='not_established'
def test_execution_boundary(tmp_path):assert var(tmp_path,lambda d:d['interface_contract'].update(producer_code_execution='allowed'))['outcome']=='not_established'
def test_boundary(tmp_path):assert var(tmp_path,lambda d:d.update(boundary='x'))['outcome']=='not_established'
