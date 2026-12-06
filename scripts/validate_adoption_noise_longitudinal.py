#!/usr/bin/env python3
import argparse,json
from pathlib import Path
S='mumei-audit-consumer-pilot.adoption-noise-longitudinal/v0';T={'schema','policy','executions','measurement_series_signals','boundary'};E={'execution','freshness_gate','ordering_deviation_count','trigger_fallback_used','source_root'}
def validate(repo,p):
 pr=[]
 try:d=json.loads(p.read_text())
 except Exception:pr.append('strict json unreadable');return out(pr)
 if set(d)!=T:pr.append('exact keys violation')
 if d.get('schema')!=S:pr.append('schema mismatch')
 if d.get('policy')!='threshold_free_longitudinal_reporting':pr.append('threshold-free policy required')
 xs=d.get('executions',[])
 if not isinstance(xs,list) or len(xs)!=3:pr.append('exactly three executions required')
 else:
  for i,x in enumerate(xs):
   if not isinstance(x,dict) or set(x)!=E:pr.append(f'executions[{i}] exact keys violation');continue
   if x['execution']!=f't7-{["third","fourth","fifth"][i]}':pr.append(f'executions[{i}] id/order mismatch')
   if not isinstance(x['ordering_deviation_count'],int) or x['ordering_deviation_count']<0:pr.append(f'executions[{i}] count invalid')
   if not isinstance(x['trigger_fallback_used'],bool):pr.append(f'executions[{i}] fallback bool required')
   fg=x['freshness_gate']
   if not isinstance(fg,dict) or fg.get('state') not in {'established','not_established'}:pr.append(f'executions[{i}] freshness state invalid')
   if fg.get('state')=='established' and fg.get('outcome') not in {'verified','not_established'}:pr.append(f'executions[{i}] freshness outcome invalid')
   if not (repo/x['source_root']).is_dir():pr.append(f'executions[{i}] source root missing')
 ss=d.get('measurement_series_signals',[])
 if not isinstance(ss,list) or len(ss)!=3:pr.append('measurement series signals must cover round-6 and two round-7 lanes')
 else:
  for i,x in enumerate(ss):
   if not isinstance(x,dict):pr.append(f'signals[{i}] object required');continue
   for f in ('refusal_rate','byte_copy_rate','not_established_rate'):
    v=x.get(f)
    if not isinstance(v,dict) or v.get('state') not in {'established','not_established'}:pr.append(f'signals[{i}].{f} invalid')
    elif v['state']=='established' and (not isinstance(v.get('rate'),(int,float)) or not 0<=v['rate']<=1):pr.append(f'signals[{i}].{f} rate invalid')
  if [x.get('round_id') for x in ss]!=['round-6','round-7','round-7'] or sorted(x.get('lane') for x in ss[1:])!=['naturalistic','protection']:pr.append('signal round/lane coverage mismatch')
  if ss[0].get('byte_copy_rate',{}).get('state')!='not_established':pr.append('round-6 byte copy must remain not_established without machine-pinned bytes')
 if 'no thresholds' not in d.get('boundary','') or 'never correctness' not in d.get('boundary','') or 'byte-tier only' not in d.get('boundary',''):pr.append('boundary insufficient')
 return out(pr)
def out(pr):return {'schema':'mumei-audit-consumer-pilot.adoption-noise-longitudinal-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'boundary':'longitudinal structure only; never correctness, adequacy, approval, productivity, or outcome-quality evidence'}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('metrics',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.metrics),sort_keys=True))
if __name__=='__main__':main()
