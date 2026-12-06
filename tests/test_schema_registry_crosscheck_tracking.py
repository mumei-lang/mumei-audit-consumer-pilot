import json
from pathlib import Path
from scripts.validate_schema_registry_crosscheck_tracking import validate
R=Path(__file__).resolve().parents[1];M=R/'metrics/schema-registry-crosscheck-tracking/v0.json'
def test_committed():
 x=validate(R,M);assert x['outcome']=='verified',x;assert x['inventory']['transition_state']=='resolved';assert x['inventory']['current_gaps']==0;assert len(x['inventory']['resolved'])==3
def var(tmp_path,fn):
 d=json.loads(M.read_text());fn(d);p=tmp_path/'x.json';p.write_text(json.dumps(d));return validate(R,p)
def test_exact_keys(tmp_path):assert var(tmp_path,lambda d:d.update(extra=1))['outcome']=='not_established'
def test_baseline_mutation(tmp_path):assert var(tmp_path,lambda d:d['baseline'].update(integration_state='established'))['outcome']=='not_established'
def test_gap_order_mutation(tmp_path):assert var(tmp_path,lambda d:d['baseline'].update(gap_literals=list(reversed(d['baseline']['gap_literals']))))['outcome']=='not_established'
def test_vocabulary_mutation(tmp_path):assert var(tmp_path,lambda d:d.update(transition_vocabulary=['resolved']))['outcome']=='not_established'
def test_boundary(tmp_path):assert var(tmp_path,lambda d:d.update(boundary='x'))['outcome']=='not_established'

def test_resolution_transition_computed(monkeypatch):
 import scripts.validate_schema_registry_crosscheck_tracking as m
 monkeypatch.setattr(m,'validate_crosscheck',lambda repo,p:{'outcome':'verified','integration_state':'established','entries':[]})
 x=validate(R,M);assert x['outcome']=='verified';assert x['inventory']['transition_state']=='resolved';assert len(x['inventory']['resolved'])==3

def test_new_gap_transition_computed(monkeypatch):
 import scripts.validate_schema_registry_crosscheck_tracking as m
 entries=[{'schema_literal':x,'classification':'integration_gap'} for x in m.BASE_GAPS]+[{'schema_literal':'mumei-demo.new/v0','classification':'integration_gap'}]
 monkeypatch.setattr(m,'validate_crosscheck',lambda repo,p:{'outcome':'verified','integration_state':'not_established','entries':entries})
 x=validate(R,M);assert x['inventory']['transition_state']=='regression_or_new_gap';assert x['inventory']['new']==['mumei-demo.new/v0']
