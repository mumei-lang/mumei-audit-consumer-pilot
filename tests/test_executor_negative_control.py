import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import validate_executor_negative_control as v


def w(tmp_path,name,x):
 p=tmp_path/name;p.write_text(json.dumps(x));return p
def test_positive_divergence(tmp_path):
 a=w(tmp_path,'a',{'rows':2,'verified':2,'problems':[]});b=w(tmp_path,'b',{'rows':2,'verified':1,'problems':['x']});r,c=v.validate(a,b);assert c==0 and r['outcome']=='verified' and r['divergence_observed']
def test_exact_agreement_is_control_failure(tmp_path):
 a=w(tmp_path,'a',{'rows':2,'verified':2,'problems':[]});b=w(tmp_path,'b',{'rows':2,'verified':2,'problems':[]});r,c=v.validate(a,b);assert c==1 and 'negative control failed' in r['problems'][0]
def test_incomplete_pinned_baseline_not_established(tmp_path):
 a=w(tmp_path,'a',{'rows':2,'verified':1,'problems':['x']});b=w(tmp_path,'b',{'rows':2,'verified':0,'problems':['x']});r,c=v.validate(a,b);assert c==1 and any('pinned replay baseline incomplete' in z for z in r['problems'])
def test_missing_bytes_fail_closed(tmp_path):
 a=w(tmp_path,'a',{'rows':1,'verified':1,'problems':[]});r,c=v.validate(a,tmp_path/'missing');assert c==1 and r['problems']==['replay result bytes absent or invalid']
