#!/usr/bin/env python3
"""Fail-closed validation for suppression-provenance coverage across available consumer records."""
import argparse
import hashlib
import json
from pathlib import Path

try:
 from scripts.evidence_containment import evidence_components, pin_read_problems
except ModuleNotFoundError:
 from evidence_containment import evidence_components, pin_read_problems
SCHEMA='mumei-audit-consumer-pilot.suppression-provenance-coverage/v0'
KEYS={'schema','entries','coverage','boundary'}
EKEYS={'execution','entry_index','fingerprint','evidence_path','evidence_sha256','evidence_byte_count','journal_state','rationale_evidence_state'}
CKEYS={'executions_scanned','suppression_governance_inputs_present','suppression_governance_inputs_missing','suppression_records_observed','suppression_records_represented','unique_fingerprints','complete_for_available_records','original_rationale_evidence_state'}
EXECUTIONS=['t7-first','t7-second','t7-third','t7-fourth','t7-fifth']
def sha(v):return isinstance(v,str) and len(v)==64 and all(c in '0123456789abcdef' for c in v)
def exact(x,keys):return isinstance(x,dict) and set(x)==keys
def strict_text(text):
 def hook(pairs):
  out={}
  for k,v in pairs:
   if k in out:raise ValueError("duplicate key")
   out[k]=v
  return out
 return json.loads(text,object_pairs_hook=hook)
def load(path,pr,label):
 try:return strict_text(path.read_text())
 except Exception:pr.append(f'{label}: unreadable json');return {}
def scan(repo):
 out=[];present=[];missing=[]
 for e in EXECUTIONS:
  rel=f'evidence/{e}-execution/raw/suppression-governance.json';p=repo/rel
  if not p.is_file():missing.append(e);continue
  present.append(e);b=p.read_bytes();digest=hashlib.sha256(b).hexdigest()
  try:d=strict_text(b.decode())
  except Exception:continue
  for i,x in enumerate(d.get('entries',[])):
   if isinstance(x,dict):out.append({'execution':e,'entry_index':i,'fingerprint':x.get('fingerprint'),'evidence_path':rel,'evidence_sha256':digest,'evidence_byte_count':len(b),'journal_state':'represented_missing_original_rationale','rationale_evidence_state':'not_established'})
 return out,present,missing
def validate(path:Path):
 pr=[];inv={};repo=path.parent.parent.parent
 d=load(path,pr,'coverage artifact')
 if not exact(d,KEYS):pr.append('coverage artifact exact keys violation')
 else:
  if d['schema']!=SCHEMA:pr.append('schema mismatch')
  if not isinstance(d['entries'],list):pr.append('entries list required')
  elif any(not exact(x,EKEYS) for x in d['entries']):pr.append('entry exact keys violation')
  if not exact(d['coverage'],CKEYS):pr.append('coverage exact keys violation')
  closure=[]
  for e in EXECUTIONS:
   eroot=repo/f'evidence/{e}-execution'
   for comp,display in evidence_components(eroot):
    if comp.is_symlink():closure.append(f'evidence path component is a symlink ({display})')
   closure+=pin_read_problems(eroot,'raw/suppression-governance.json')
  if closure:
   return {'schema':'mumei-audit-consumer-pilot.suppression-provenance-coverage-validation/v0','outcome':'not_established','problems':['fixed evidence read closure — zero bytes read: '+'; '.join(closure[:3])],'inventory':{'entries':0,'present_inputs':0,'missing_inputs':0},'boundary':'coverage structure only; never correctness, adequacy, approval, justification, defect truth, detection, resolution, semantic equivalence, or outcome-quality evidence'}
  expected,present,missing=scan(repo)
  if sorted(d.get('entries',[]),key=lambda x:(x.get('execution',''),x.get('entry_index',-1)))!=sorted(expected,key=lambda x:(x['execution'],x['entry_index'])):pr.append('coverage entries do not recompute from suppression governance bytes')
  for i,x in enumerate(d.get('entries',[])):
   if not sha(x.get('fingerprint')):pr.append(f'entries[{i}].fingerprint malformed')
   if not sha(x.get('evidence_sha256')):pr.append(f'entries[{i}].evidence_sha256 malformed')
   rel=x.get('evidence_path')
   if not isinstance(rel,str) or Path(rel).is_absolute() or '..' in Path(rel).parts:pr.append(f'entries[{i}].evidence_path unsafe')
  c=d.get('coverage',{})
  if exact(c,CKEYS):
   if c['executions_scanned']!=EXECUTIONS:pr.append('executions scanned mismatch')
   if c['suppression_governance_inputs_present']!=present or c['suppression_governance_inputs_missing']!=missing:pr.append('input presence inventory mismatch')
   if c['suppression_records_observed']!=len(expected) or c['suppression_records_represented']!=len(expected):pr.append('record counts do not recompute')
   if c['unique_fingerprints']!=len({x['fingerprint'] for x in expected}):pr.append('unique fingerprint count mismatch')
   if c['complete_for_available_records'] is not True:pr.append('available-record coverage incomplete')
   if c['original_rationale_evidence_state']!='not_established':pr.append('original rationale absence must remain explicit')
  if 'not_established' not in d.get('boundary','') or 'correctness' not in d.get('boundary',''):pr.append('boundary insufficient')
 inv={'entries':len(d.get('entries',[])) if isinstance(d,dict) else 0,'present_inputs':len(present) if 'present' in locals() else 0,'missing_inputs':len(missing) if 'missing' in locals() else 0}
 return {'schema':'mumei-audit-consumer-pilot.suppression-provenance-coverage-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':inv,'boundary':'coverage structure only; never correctness, adequacy, approval, justification, defect truth, detection, resolution, semantic equivalence, or outcome-quality evidence'}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('path',type=Path);print(json.dumps(validate(ap.parse_args().path),sort_keys=True))
if __name__=='__main__':main()
