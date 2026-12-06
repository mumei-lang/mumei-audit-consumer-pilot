import json,tempfile
from pathlib import Path
from scripts.validate_replay_sidecar_recheck import validate,scan
A=Path('metrics/replay-sidecar-recheck/v0.json')
def L():return json.loads(A.read_text())
def M(d):
 with tempfile.NamedTemporaryFile('w',suffix='.json') as f:json.dump(d,f);f.flush();return validate(Path('.'),Path(f.name))
def test_verified():r=validate(Path('.'),A);assert r['outcome']=='verified',r['problems']
def test_counts():x=L();assert [(x['rounds'][f'round{n}']['port_count'],x['rounds'][f'round{n}']['report_row_count']) for n in (4,5,6)]==[(41,34),(41,31),(75,31)]
def test_replay_counts_not_verifiable():x=L();assert x['producer_claim_assessment']['replay_outcome_counts_independently_verifiable'] is False;assert x['producer_claim_assessment']['producer_escalation_required'] is True
def test_ts01_inconsistency():x=L();assert x['producer_claim_assessment']['ts01_d07_run2_false_acceptance_claim_supported'] is False;assert x['producer_claim_assessment']['ts01_d07_run2_consumer_observation']['buggy_outcome']=='inconclusive'
def test_scan_clean():assert scan(Path('.'))[1]==[]
def test_mutation_fails():d=L();d['producer_claim_assessment']['replay_outcome_counts_independently_verifiable']=True;assert M(d)['outcome']=='not_established'
def test_workflow():t=Path('.github/workflows/consumer-semantics.yml').read_text();assert 'tests/test_replay_sidecar_recheck.py' in t and 'scripts/validate_replay_sidecar_recheck.py' in t
