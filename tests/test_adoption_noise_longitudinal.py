import json
from pathlib import Path
from scripts.validate_adoption_noise_longitudinal import validate
R=Path(__file__).resolve().parents[1];M=R/'metrics/adoption-noise-longitudinal/v0.json'
def test_committed():assert validate(R,M)['outcome']=='verified',validate(R,M)
def var(tmp_path,fn):
 d=json.loads(M.read_text());fn(d);p=tmp_path/'m.json';p.write_text(json.dumps(d));return validate(R,p)
def test_exact_keys(tmp_path):assert var(tmp_path,lambda d:d.update(x=1))['outcome']=='not_established'
def test_count(tmp_path):assert var(tmp_path,lambda d:d['executions'].pop())['outcome']=='not_established'
def test_bad_count(tmp_path):assert var(tmp_path,lambda d:d['executions'][0].update(ordering_deviation_count=-1))['outcome']=='not_established'
def test_bad_freshness(tmp_path):assert var(tmp_path,lambda d:d['executions'][0].update(freshness_gate={'state':'bad'}))['outcome']=='not_established'
def test_threshold_policy(tmp_path):assert var(tmp_path,lambda d:d.update(policy='thresholded'))['outcome']=='not_established'
def test_boundary(tmp_path):assert var(tmp_path,lambda d:d.update(boundary='x'))['outcome']=='not_established'


def test_real_data_signals_present():
 import json
 d=json.loads((R/'metrics/adoption-noise-longitudinal/v0.json').read_text())
 ss=d['measurement_series_signals'];assert len(ss)==8
 assert ss[6]['refusal_rate']['numerator'] in {27,58}
 assert ss[5]['byte_copy_rate']['state']=='established';assert ss[5]['byte_copy_rate']['numerator']==1;assert ss[5]['byte_copy_rate']['denominator']==31;assert ss[0]['refusal_rate']['state']=='established';assert ss[0]['byte_copy_rate']['state']=='not_established'

def test_copy_era_upgrade_fails(tmp_path):
 assert 'verified'!=var(tmp_path,lambda d:d['measurement_series_signals'][0]['byte_copy_rate'].update(state='established',rate=0.032))['outcome']


def test_refusal_value_mutation_fails(tmp_path):
 assert 'verified'!=var(tmp_path,lambda d:d['measurement_series_signals'][1]['refusal_rate'].update(numerator=1))['outcome']

def test_not_established_value_mutation_fails(tmp_path):
 assert 'verified'!=var(tmp_path,lambda d:d['measurement_series_signals'][2]['not_established_rate'].update(rate=0.5))['outcome']
