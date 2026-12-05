#!/usr/bin/env python3
"""Validate audit-baseline suppression governance records."""
import argparse
import json
import sys
from pathlib import Path

SCHEMA='mumei-audit-consumer-pilot.suppression-governance/v0'
RESULT_SCHEMA='mumei-audit-consumer-pilot.suppression-governance-validation/v0'
BOUNDARY='suppression governance evidence only — never correctness, adequacy, approval, defect absence, detection, resolution, separation, or semantic-equivalence evidence'
def strict(p):
 def hook(ps):
  o={}
  for k,v in ps:
   if k in o:raise ValueError('duplicate key '+k)
   o[k]=v
  return o
 return json.loads(p.read_text(),object_pairs_hook=hook)
def validate(governance_path,baseline_path):
 probs=[]
 try:g=strict(governance_path)
 except (OSError,ValueError,json.JSONDecodeError) as e:return {'schema':RESULT_SCHEMA,'outcome':'not_established','problems':['governance record unreadable: '+type(e).__name__]},1
 try:b=strict(baseline_path)
 except (OSError,ValueError,json.JSONDecodeError) as e:return {'schema':RESULT_SCHEMA,'outcome':'not_established','problems':['audit baseline unreadable: '+type(e).__name__]},1
 if set(g)!={'schema','entries','boundary'}:probs.append('governance exact keys violation')
 if g.get('schema')!=SCHEMA:probs.append('governance schema mismatch')
 if g.get('boundary')!=BOUNDARY:probs.append('governance boundary mismatch')
 entries=g.get('entries') if isinstance(g.get('entries'),list) else []
 seen=set()
 for i,e in enumerate(entries):
  lab=f'entries[{i}]'
  if not isinstance(e,dict) or set(e)!={'fingerprint','decision','decided_by','decided_at','rationale','reversal_procedure','evidence_reference'}:
   probs.append(lab+' exact keys violation');continue
  fp=e['fingerprint']
  if not isinstance(fp,str) or len(fp)!=64 or any(c not in '0123456789abcdef' for c in fp):probs.append(lab+'.fingerprint malformed')
  if fp in seen:probs.append(lab+'.fingerprint duplicate')
  seen.add(fp)
  if e['decision'] not in {'suppress','reverse-suppression'}:probs.append(lab+'.decision unknown')
  for k in ('decided_by','decided_at','rationale','reversal_procedure','evidence_reference'):
   if not isinstance(e[k],str) or not e[k]:probs.append(f'{lab}.{k} required')
 fps=b.get('fingerprints') if isinstance(b.get('fingerprints'),list) else []
 active={x for x in fps if isinstance(x,str)}
 governed={e.get('fingerprint') for e in entries if isinstance(e,dict) and e.get('decision')=='suppress'}
 missing=sorted(active-governed);extra=sorted(governed-active)
 if missing or extra:probs.append(f'active suppression governance mismatch missing={missing} extra={extra}')
 out={'schema':RESULT_SCHEMA,'outcome':'verified' if not probs else 'not_established','active_suppressions':len(active),'governed_suppressions':len(governed),'boundary':BOUNDARY,'problems':probs}
 return out,0 if not probs else 1
def main():
 p=argparse.ArgumentParser();p.add_argument('governance',type=Path);p.add_argument('baseline',type=Path);a=p.parse_args();r,c=validate(a.governance,a.baseline);print(json.dumps(r,indent=2,sort_keys=True));return c
if __name__=='__main__':sys.exit(main())
