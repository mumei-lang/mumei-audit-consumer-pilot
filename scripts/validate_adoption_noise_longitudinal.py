#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parent))
import evidence_containment as ec

S='mumei-audit-consumer-pilot.adoption-noise-longitudinal/v0';T={'schema','policy','executions','measurement_series_signals','boundary'};E={'execution','freshness_gate','ordering_deviation_count','trigger_fallback_used','source_root'}

def _fixed_json(repo,rel,label,pr):
 data=ec.guarded_fixed_read_bytes(repo,rel,label,pr)
 if data is None:return None
 try:return json.loads(data)
 except (ValueError,TypeError):return None

def _rows_total(plan):
 return sum(len(((plan.get('cohorts') or {}).get(c) or {}).get('keys') or []) for c in ('training','held_out','auxiliary','confirmatory'))

def _outcome_counts(repo,base_rel,pr):
 total=ne=0
 for c in ('training','held_out','auxiliary','confirmatory'):
  d=_fixed_json(repo,f'{base_rel}/report.{c}.json',f'{base_rel} report.{c}',pr)
  if isinstance(d,dict):
   rows=d.get('rows',[]);total+=len(rows);ne+=sum(1 for r in rows if r.get('classification')=='not_established')
 return ne,total

def check_real_series(repo,d,pr):
 ss=d.get('measurement_series_signals',[])
 if not isinstance(ss,list) or len(ss)!=8:return
 try:
  r6rel='evidence/iteration2-real-bundles/round6'
  p6=_fixed_json(repo,f'{r6rel}/plan.json','round-6 plan',pr);ref6=len((p6.get('candidate_generation') or {}).get('refused_rows') or []);den6=_rows_total(p6);ne6,tot6=_outcome_counts(repo,r6rel,pr)
  for j in range(1,6):
   brel=f'evidence/iteration2-real-bundles/round{j}';plan=_fixed_json(repo,f'{brel}/plan.json',f'round-{j} plan',pr);ref=len((plan.get('candidate_generation') or {}).get('refused_rows') or []);den=_rows_total(plan);ne,tot=_outcome_counts(repo,brel,pr);x=ss[j-1]
   for f,n,dd in [('refusal_rate',ref,den),('not_established_rate',ne,tot)]:
    v=x.get(f) or {}
    if v.get('numerator')!=n or v.get('denominator')!=dd or v.get('rate')!=n/dd:pr.append(f'round-{j} {f} does not recompute')
   if (x.get('byte_copy_rate') or {}).get('state')!='not_established':pr.append(f'round-{j} byte-copy must remain not_established')
  x=ss[5]
  for f,n,den in [('refusal_rate',ref6,den6),('not_established_rate',ne6,tot6)]:
   v=x.get(f) or {}
   if v.get('numerator')!=n or v.get('denominator')!=den or v.get('rate')!=n/den:pr.append(f'round-6 {f} does not recompute')
  import re
  text=ec.guarded_fixed_read_text(repo,'evidence/iteration2-real-bundles/round7/round7-measurement-report.md','round-7 measurement report',pr)
  if text is None:raise ValueError('report unreadable')
  m=re.search(r'^\| baseline-copy-byte-identical \| (\d+) \| (\d+) \|$',text,re.MULTILINE)
  if not m:pr.append('round-7 byte-copy table row missing');return
  copies={'protection':int(m.group(1)),'naturalistic':int(m.group(2))}
  try:
   from scripts.validate_round6_byte_copy_backfill import validate as validate_backfill
   # caller-side zero-byte closure: the backfill artifact path is fixed evidence
   # composed by this validator, not operator-supplied trusted input, so the
   # callee's trusted-artifact boundary cannot be delegated the containment
   # decision. Closure failure degrades as unreadable without reading a byte.
   backfill_rel='evidence/semantic-copy-round6-byte-copy-backfill/v0.json'
   backfill_closure=ec.pin_read_problems(repo,backfill_rel)
   if backfill_closure:
    pr.extend(f'round-6 byte-copy backfill: {x}' for x in backfill_closure)
    raise ValueError('backfill artifact closure failure')
   bv=validate_backfill(repo,repo/backfill_rel)
   inv=bv.get('inventory') or {};v=x.get('byte_copy_rate') or {}
   if bv.get('outcome')!='verified' or v.get('numerator')!=inv.get('byte_copy_count') or v.get('denominator')!=inv.get('measured_rows') or v.get('rate')!=inv.get('rate'):pr.append('round-6 byte_copy_rate does not recompute from backfill')
  except Exception as e:pr.append(f'round-6 byte-copy backfill unreadable: {e.__class__.__name__}')
  for x in ss[6:]:
   lane=x.get('lane');lrel=f'evidence/iteration2-real-bundles/round7/{lane}'
   plan=_fixed_json(repo,f'{lrel}/plan.json',f'round-7 {lane} plan',pr);ref=len((plan.get('candidate_generation') or {}).get('refused_rows') or []);den=_rows_total(plan);ne,tot=_outcome_counts(repo,lrel,pr)
   for f,n,dd in [('refusal_rate',ref,den),('not_established_rate',ne,tot),('byte_copy_rate',copies[lane],tot)]:
    v=x.get(f) or {}
    if v.get('numerator')!=n or v.get('denominator')!=dd or v.get('rate')!=n/dd:pr.append(f'round-7 {lane} {f} does not recompute')
 except Exception as e:pr.append(f'real series evidence unreadable: {e.__class__.__name__}')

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
 if not isinstance(ss,list) or len(ss)!=8:pr.append('measurement series signals must cover rounds 1-6 and two round-7 lanes')
 else:
  for i,x in enumerate(ss):
   if not isinstance(x,dict):pr.append(f'signals[{i}] object required');continue
   for f in ('refusal_rate','byte_copy_rate','not_established_rate'):
    v=x.get(f)
    if not isinstance(v,dict) or v.get('state') not in {'established','not_established'}:pr.append(f'signals[{i}].{f} invalid')
    elif v['state']=='established' and (not isinstance(v.get('rate'),(int,float)) or not 0<=v['rate']<=1):pr.append(f'signals[{i}].{f} rate invalid')
  if [x.get('round_id') for x in ss]!=[f'round-{i}' for i in range(1,7)]+['round-7','round-7'] or sorted(x.get('lane') for x in ss[6:])!=['naturalistic','protection']:pr.append('signal round/lane coverage mismatch')
  if ss[5].get('byte_copy_rate',{}).get('state')!='established':pr.append('round-6 byte copy must be established from machine-pinned backfill')
 if 'no thresholds' not in d.get('boundary','') or 'never correctness' not in d.get('boundary','') or 'byte-tier only' not in d.get('boundary',''):pr.append('boundary insufficient')
 if not pr:check_real_series(repo,d,pr)
 return out(pr)
def out(pr):return {'schema':'mumei-audit-consumer-pilot.adoption-noise-longitudinal-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'boundary':'longitudinal structure only; never correctness, adequacy, approval, productivity, or outcome-quality evidence'}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('metrics',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.metrics),sort_keys=True))
if __name__=='__main__':main()
