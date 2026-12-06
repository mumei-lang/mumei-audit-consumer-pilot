import json
from pathlib import Path
from scripts.validate_adoption_noise_threshold_preregistration import validate
A=Path('profiles/adoption-noise-threshold-preregistration/v0.json')

def test_threshold_preregistration_structure():
 r=validate(Path('.'),A)
 assert r['outcome']=='verified',r['problems']
 assert r['inventory']['thresholds_set']==0 and r['inventory']['observations_disjoint'] is True

def test_threshold_preregistration_overlap_fails(tmp_path):
 d=json.loads(A.read_text());d['evaluation_exclusion']['evaluation_observations']=['round1']
 p=tmp_path/'x.json';p.write_text(json.dumps(d));assert validate(Path('.'),p)['outcome']=='not_established'

def test_threshold_preregistration_numeric_threshold_fails(tmp_path):
 d=json.loads(A.read_text());d['metric_thresholds']=[{'metric':'x'}]
 p=tmp_path/'x.json';p.write_text(json.dumps(d));assert validate(Path('.'),p)['outcome']=='not_established'
