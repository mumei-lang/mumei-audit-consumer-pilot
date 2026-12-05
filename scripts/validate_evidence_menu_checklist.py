#!/usr/bin/env python3
"""Validate T3 migration evidence-menu checklist artifacts."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

SCHEMA='mumei-audit-consumer-pilot.evidence-menu-checklist/v0'
RESULT_SCHEMA='mumei-audit-consumer-pilot.evidence-menu-checklist-validation/v0'
CLASSES={'internal_consistency','digest_integrity','schema_exactness','artifact_byte_verdict_agreement','denominator_accounting','supersession_handling','exact_replay'}
STATUS={'verified','not_established','not_applicable'}
BOUNDARY='consumer evidence-menu validation covers checklist structure and digest binding only — never correctness, adequacy, approval, resolution, separation, detection, semantic equivalence, actor truth, timestamp truth, access-log completeness, or uniform-blind truth'
def sha(b): return hashlib.sha256(b).hexdigest()
def parse(p,problems):
 def hook(ps):
  o={}
  for k,v in ps:
   if k in o: raise ValueError('duplicate key '+k)
   o[k]=v
  return o
 try:return json.loads(p.read_text(),object_pairs_hook=hook)
 except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as e: problems.append(f'{p.name}: strict JSON parse failed: {e}')
def exact(x,keys,label,problems):
 if not isinstance(x,dict): problems.append(label+': object required'); return False
 if set(x)!=keys: problems.append(f'{label}: exact keys violation missing={sorted(keys-set(x))} extra={sorted(set(x)-keys)}'); return False
 return True
def validate(path):
 problems=[]; root=Path(path).resolve(); p=root/'EVIDENCE_MENU_CHECKLIST.json'; doc=parse(p,problems) if p.is_file() else problems.append('EVIDENCE_MENU_CHECKLIST.json absent')
 if isinstance(doc,dict) and exact(doc,{'schema','subject','checks','boundary'},'checklist',problems):
  if doc['schema']!=SCHEMA: problems.append('checklist.schema: unknown schema')
  if doc['boundary']!=BOUNDARY: problems.append('checklist.boundary: exact mismatch')
  s=doc['subject']
  if exact(s,{'bundle_path','bundle_pin_sha256','plan_digest'},'subject',problems):
   for k in ('bundle_pin_sha256','plan_digest'):
    if not isinstance(s[k],str) or len(s[k])!=64: problems.append('subject.'+k+': malformed')
   bp=(root/s['bundle_path']).resolve() if isinstance(s.get('bundle_path'),str) else None
   if bp is None or not str(bp).startswith(str(root)+'/') or not (bp/'PINNED_SOURCE.json').is_file(): problems.append('subject.bundle_path: unresolved inside checklist root')
   elif sha((bp/'PINNED_SOURCE.json').read_bytes())!=s['bundle_pin_sha256']: problems.append('subject.bundle_pin_sha256: mismatch')
  seen=set()
  if not isinstance(doc['checks'],list) or not doc['checks']: problems.append('checks: non-empty array required')
  else:
   for i,c in enumerate(doc['checks']):
    lab=f'checks[{i}]'
    if not exact(c,{'id','evidence_class','status','evidence_reference','notes'},lab,problems): continue
    if not isinstance(c['id'],str) or not c['id']: problems.append(lab+'.id: required')
    if c['id'] in seen: problems.append(lab+'.id: duplicate')
    seen.add(c['id'])
    if c['evidence_class'] not in CLASSES: problems.append(lab+'.evidence_class: unknown')
    if c['status'] not in STATUS: problems.append(lab+'.status: unknown')
    if not isinstance(c['evidence_reference'],str) or not c['evidence_reference']: problems.append(lab+'.evidence_reference: required')
    if not isinstance(c['notes'],str): problems.append(lab+'.notes: string required')
 scope=['strict checklist schema exactness','subject bundle digest binding','evidence class/status vocabulary enforcement','duplicate checklist entry rejection']
 out={'schema':RESULT_SCHEMA,'outcome':'verified' if not problems else 'not_established','consumer_verified':scope if not problems else [],'consumer_verification_scope':scope,'producer_declared_not_consumer_verified':['semantic correctness, approval, resolution, separation, detection, semantic equivalence, actor truth, timestamp truth, access-log completeness, and uniform-blind truth'],'problems':problems}
 return out,0 if not problems else 1
def main():
 a=argparse.ArgumentParser(); a.add_argument('checklist_root',type=Path); x=a.parse_args(); r,c=validate(x.checklist_root); print(json.dumps(r,indent=2)); return c
if __name__=='__main__': sys.exit(main())
