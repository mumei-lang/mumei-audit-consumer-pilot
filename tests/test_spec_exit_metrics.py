import json
from pathlib import Path
from scripts.validate_spec_exit_metrics import validate
R=Path(__file__).resolve().parents[1];M=R/'metrics/spec-exit-metrics/v0.json'
def test_committed():assert validate(R,M)['outcome']=='verified',validate(R,M)
def var(tmp_path,fn):
 d=json.loads(M.read_text());fn(d);p=tmp_path/'m.json';p.write_text(json.dumps(d));return validate(R,p)
def test_exact_keys(tmp_path):assert 'verified'!=var(tmp_path,lambda d:d.update(x=1))['outcome']
def test_round_count(tmp_path):assert 'verified'!=var(tmp_path,lambda d:d['metrics'].pop())['outcome']
def test_missing_reason(tmp_path):
 def m(d):
  d['metrics'][0]['resolution_rate']={'state':'not_established'}
 assert 'verified'!=var(tmp_path,m)['outcome']
def test_bad_rate(tmp_path):assert 'verified'!=var(tmp_path,lambda d:d['metrics'][5]['refusal_rate'].update(rate=2))['outcome']
def test_bad_lane_rate(tmp_path):assert 'verified'!=var(tmp_path,lambda d:d['metrics'][6]['refusal_rate']['lanes']['protection'].update(rate=-.1))['outcome']
def test_boundary(tmp_path):assert 'verified'!=var(tmp_path,lambda d:d.update(boundary='x'))['outcome']


def test_round7_real_values_established():
 d=json.loads(M.read_text());r7=d['metrics'][6]
 assert r7['resolution_rate']['lanes']['protection']['rate']==12/29
 assert r7['resolution_rate']['lanes']['naturalistic']['rate']==8/60
 assert r7['copy_tier_distribution']['lanes']['naturalistic']['counts']['baseline-copy-byte-identical']==23

def test_round7_value_mutation_fails(tmp_path):
 assert 'verified'!=var(tmp_path,lambda d:d['metrics'][6]['resolution_rate']['lanes']['protection'].update(rate=0.5))['outcome']

def test_round7_copy_mutation_fails(tmp_path):
 assert 'verified'!=var(tmp_path,lambda d:d['metrics'][6]['copy_tier_distribution']['lanes']['naturalistic']['counts'].update(other=36))['outcome']
