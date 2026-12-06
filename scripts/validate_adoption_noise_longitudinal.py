#!/usr/bin/env python3
import argparse,json
from pathlib import Path
S='mumei-audit-consumer-pilot.adoption-noise-longitudinal/v0';T={'schema','policy','executions','boundary'};E={'execution','freshness_gate','ordering_deviation_count','trigger_fallback_used','source_root'}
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
 if 'no thresholds' not in d.get('boundary','') or 'never correctness' not in d.get('boundary',''):pr.append('boundary insufficient')
 return out(pr)
def out(pr):return {'schema':'mumei-audit-consumer-pilot.adoption-noise-longitudinal-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'boundary':'longitudinal structure only; never correctness, adequacy, approval, productivity, or outcome-quality evidence'}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('metrics',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.metrics),sort_keys=True))
if __name__=='__main__':main()
