#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import evidence_containment as ec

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

def _fixed_json(repo,rel,label,pr):
 data=ec.guarded_fixed_read_bytes(repo,rel,label,pr)
 if data is None:return None
 return json.loads(data)

def round7_expected(repo,pr):
 import re
 lanes={};tiers={}
 for lane in ('protection','naturalistic'):
  total=res=0
  for cohort in ('training','held_out','auxiliary','confirmatory'):
   d=_fixed_json(repo,f'evidence/iteration2-real-bundles/round7/{lane}/report.{cohort}.json',f'round-7 {lane} report.{cohort}',pr)
   if isinstance(d,dict):
    rows=d.get('rows',[]);total+=len(rows);res+=sum(1 for r in rows if r.get('classification')=='false_acceptance_resolution')
  lanes[lane]=(res,total,res/total if total else None)
 text=ec.guarded_fixed_read_text(repo,'evidence/iteration2-real-bundles/round7/round7-measurement-report.md','round-7 measurement report',pr)
 if text is None:raise ValueError('report unreadable')
 counts={lane:{} for lane in lanes}
 for line in text.splitlines():
  m=re.match(r'^\| (baseline-copy-byte-identical|baseline-copy-normalized|exemplar-copy-shaped|other|alpha-renamed semantic copy) \| (\d+) \| (\d+) \|$',line)
  if m:
   counts['protection'][m.group(1)]=int(m.group(2));counts['naturalistic'][m.group(1)]=int(m.group(3))
 for lane,cs in counts.items(): tiers[lane]=(cs,sum(cs.values()))
 return lanes,tiers

def check_round7(repo,d,pr):
 try:res,copy=round7_expected(repo,pr)
 except Exception:pr.append('round-7 metric source evidence unreadable');return
 m=next((x for x in d.get('metrics',[]) if isinstance(x,dict) and x.get('round_id')=='round-7'),{})
 rr=(m.get('resolution_rate') or {}).get('lanes') or {}
 for lane,(resolved,measured,rate) in res.items():
  got=rr.get(lane) or {}
  if got.get('resolved_rows')!=resolved or got.get('measured_rows')!=measured or got.get('rate')!=rate:pr.append(f'round-7 resolution {lane} mismatch')
 cc=(m.get('copy_tier_distribution') or {}).get('lanes') or {}
 for lane,(counts,measured) in copy.items():
  got=cc.get(lane) or {}
  if got.get('counts')!=counts or got.get('measured_rows')!=measured:pr.append(f'round-7 copy tier {lane} mismatch')
  else:
   for k,v in counts.items():
    if (got.get('distribution') or {}).get(k)!=(v/measured if measured else None):pr.append(f'round-7 copy tier {lane} distribution mismatch')

def check_rounds16(repo,d,pr):
 try:
  for i in range(1,7):
   plan=_fixed_json(repo,f'evidence/iteration2-real-bundles/round{i}/plan.json',f'round-{i} plan',pr)
   keys={(x.get('id'),x.get('run')) for c in ('training','confirmatory','held_out','auxiliary') for x in plan.get('cohorts',{}).get(c,{}).get('keys',[]) if isinstance(x,dict)}
   frozen=len(keys);ref=len((plan.get('candidate_generation') or {}).get('refused_rows') or [])
   total=res=0
   for c in ('training','confirmatory','held_out','auxiliary'):
    rd=_fixed_json(repo,f'evidence/iteration2-real-bundles/round{i}/report.{c}.json',f'round-{i} report.{c}',pr)
    if isinstance(rd,dict):
     rows=rd.get('rows',[]);total+=len(rows);res+=sum(1 for r in rows if r.get('classification')=='false_acceptance_resolution')
   m=next((x for x in d.get('metrics',[]) if isinstance(x,dict) and x.get('round_id')==f'round-{i}'),{})
   rf=m.get('refusal_rate') or {};rr=m.get('resolution_rate') or {}
   if rf.get('frozen_rows')!=frozen or rf.get('generation_refused_rows')!=ref or rf.get('rate')!=ref/frozen:pr.append(f'round-{i} refusal does not recompute')
   if rr.get('measured_rows')!=total or rr.get('resolved_rows')!=res or rr.get('rate')!=res/total:pr.append(f'round-{i} resolution does not recompute')
  bf=_fixed_json(repo,'evidence/semantic-copy-round6-byte-copy-backfill/v0.json','round-6 byte-copy backfill',pr)
  ag=bf['aggregate'];m=next(x for x in d.get('metrics',[]) if x.get('round_id')=='round-6');cc=m.get('copy_tier_distribution') or {}
  counts={'byte-expression-copy':ag['byte_copy_count'],'other':ag['measured_rows']-ag['byte_copy_count']}
  if cc.get('counts')!=counts or cc.get('measured_rows')!=ag['measured_rows']:pr.append('round-6 byte-copy distribution does not recompute')
 except Exception as e:pr.append(f'rounds 1-6 metric source evidence unreadable: {e.__class__.__name__}')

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
     if 'lanes' in v and f!='copy_tier_distribution':vals=[x.get('rate') for x in v['lanes'].values()]
     if not vals and f!='copy_tier_distribution':pr.append(f'{m["round_id"]}.{f} established rate missing')
     if any(not isinstance(x,(int,float)) or x<0 or x>1 for x in vals):pr.append(f'{m["round_id"]}.{f} established rate invalid')
     if f=='copy_tier_distribution' and 'lanes' in v:
      for lane,lv in v['lanes'].items():
       if not isinstance(lv.get('counts'),dict) or not isinstance(lv.get('distribution'),dict) or not isinstance(lv.get('measured_rows'),int):pr.append(f'{m["round_id"]}.{f}.{lane} distribution shape invalid')
  if set(ids)!=ROUNDS:pr.append('round coverage mismatch')
 if 'never correctness' not in d.get('boundary',''):pr.append('boundary insufficient')
 if not pr:
  check_rounds16(repo,d,pr)
  if any((m.get('resolution_rate') or {}).get('state')=='established' or (m.get('copy_tier_distribution') or {}).get('state')=='established' for m in ms if isinstance(m,dict)):check_round7(repo,d,pr)
 return out(pr)
def out(pr):return {'schema':'mumei-audit-consumer-pilot.spec-exit-metrics-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'boundary':'metric structure only; never correctness, adequacy, approval, measurement truth, or outcome-quality evidence'}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('metrics',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.metrics),sort_keys=True))
if __name__=='__main__':main()
