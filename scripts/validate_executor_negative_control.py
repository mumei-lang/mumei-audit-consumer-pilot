#!/usr/bin/env python3
"""Evaluate executor-environment negative-control replay pairs."""
import argparse
import json
import sys
from pathlib import Path

SCHEMA='mumei-audit-consumer-pilot.executor-negative-control-validation/v0'
BOUNDARY='executor environment sensitivity evidence only — never correctness, adequacy, approval, detection, resolution, separation, or semantic-equivalence evidence'
def load(p):
 try:return json.loads(Path(p).read_text())
 except (OSError,json.JSONDecodeError):return None
def validate(pinned,altered):
 probs=[];a=load(pinned);b=load(altered)
 if not isinstance(a,dict) or not isinstance(b,dict):return {'schema':SCHEMA,'outcome':'not_established','problems':['replay result bytes absent or invalid'],'boundary':BOUNDARY},1
 for lab,x in [('pinned',a),('altered',b)]:
  if not isinstance(x.get('rows'),int) or not isinstance(x.get('verified'),int) or not isinstance(x.get('problems'),list):probs.append(lab+' replay result shape malformed')
 if probs:return {'schema':SCHEMA,'outcome':'not_established','problems':probs,'boundary':BOUNDARY},1
 diverged=b.get('problems')!=[] or b.get('verified')!=b.get('rows')
 if not diverged:probs.append('negative control failed: altered environment still exactly agreed')
 pinned_complete=a.get('verified')==a.get('rows') and not a.get('problems')
 result={'schema':SCHEMA,'outcome':'verified' if diverged and pinned_complete else 'not_established','pinned_rows':a['rows'],'pinned_verified':a['verified'],'altered_rows':b['rows'],'altered_verified':b['verified'],'divergence_observed':diverged,'boundary':BOUNDARY,'problems':probs if pinned_complete else probs+['pinned replay baseline incomplete; negative control cannot establish closure sensitivity']}
 return result,0 if result['outcome']=='verified' else 1
def main():
 p=argparse.ArgumentParser();p.add_argument('pinned');p.add_argument('altered');a=p.parse_args();r,c=validate(a.pinned,a.altered);print(json.dumps(r,indent=2,sort_keys=True));return c
if __name__=='__main__':sys.exit(main())
