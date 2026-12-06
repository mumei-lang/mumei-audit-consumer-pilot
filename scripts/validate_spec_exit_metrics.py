#!/usr/bin/env python3
import argparse,json
from pathlib import Path
S='mumei-audit-consumer-pilot.spec-exit-metrics/v0';T={'schema','source_series_index','metrics','boundary'};ROUNDS={f'round-{i}' for i in range(1,8)}
def strict(p,pr):
 def h(ps):
  o={}
  for k,v in ps:
   if k in o:raise ValueError('duplicate')
   o[k]=v
  return o
 try:return json.loads(p.read_text(),object_pairs_hook=h)
 except Exception:pr.append('strict json unreadable')
def validate(repo,p):
 pr=[];d=strict(p,pr)
 if not isinstance(d,dict):return out(pr)
 if set(d)!=T:pr.append('exact keys violation')
 if d.get('schema')!=S:pr.append('schema mismatch')
 ms=d.get('metrics',[])
 if not isinstance(ms,list) or len(ms)!=7:pr.append('metrics must cover seven rounds')
 else:
  ids=[]
  for i,m in enumerate(ms):
   if not isinstance(m,dict) or set(m)!={'round_id','resolution_rate','copy_tier_distribution','refusal_rate'}:pr.append(f'metrics[{i}] exact keys violation');continue
   ids.append(m['round_id'])
   for f in ('resolution_rate','copy_tier_distribution','refusal_rate'):
    v=m[f]
    if not isinstance(v,dict) or v.get('state') not in {'established','not_established'}:pr.append(f'{m["round_id"]}.{f} state invalid');continue
    if v['state']=='not_established' and 'reason' not in v:pr.append(f'{m["round_id"]}.{f} reason required')
    if v['state']=='established':
     vals=[]
     if 'rate' in v:vals=[v['rate']]
     if 'lanes' in v:vals=[x.get('rate') for x in v['lanes'].values()]
     if not vals or any(not isinstance(x,(int,float)) or x<0 or x>1 for x in vals):pr.append(f'{m["round_id"]}.{f} established rate invalid')
  if set(ids)!=ROUNDS:pr.append('round coverage mismatch')
 if 'never correctness' not in d.get('boundary',''):pr.append('boundary insufficient')
 return out(pr)
def out(pr):return {'schema':'mumei-audit-consumer-pilot.spec-exit-metrics-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'boundary':'metric structure only; never correctness, adequacy, approval, measurement truth, or outcome-quality evidence'}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('metrics',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.metrics),sort_keys=True))
if __name__=='__main__':main()
