#!/usr/bin/env python3
import argparse,hashlib,json
from pathlib import Path
try:
 import evidence_containment as ec
except ImportError:
 import sys as _sysc
 _sysc.path.insert(0,str(Path(__file__).resolve().parent))
 import evidence_containment as ec
S='mumei-audit-consumer-pilot.v074-tag-decision-evidence-index/v0';ROOT={'schema','source_inventory','entries','boundary'};E={'element','verification_status','verification_layer','inventory_state','reason','digest_pins'};P={'path','sha256','byte_count'}
def strict(p):
 def h(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=h)
def validate(repo,p):
 pr=[]
 try:d=strict(p)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 if set(d)!=ROOT:pr.append('exact root keys violation')
 if d.get('schema')!=S:pr.append('schema mismatch')
 sp=d.get('source_inventory')
 srp=ec.pin_read_problems(repo,sp) if isinstance(sp,str) else []
 if srp:pr.extend(srp);src={'entries':[]}
 elif sp!='metrics/v074-release-readiness-inventory/v0.json' or not (repo/sp).is_file():pr.append('source inventory missing');src={'entries':[]}
 else:src=strict(repo/sp)
 sm={e.get('element'):e for e in src.get('entries',[])}
 entries=d.get('entries')
 if not isinstance(entries,list):pr.append('entries not list');entries=[]
 counts={x:0 for x in ['verified','partial','not_established']}
 for i,e in enumerate(entries):
  if not isinstance(e,dict) or set(e)!=E:pr.append(f'entry {i} exact keys violation');continue
  if e['verification_status'] not in counts or e['inventory_state'] not in {'established','partial','gap'}:pr.append(f'entry {i} invalid status')
  else:counts[e['verification_status']]+=1
  exp={'established':'verified','partial':'partial','gap':'not_established'}.get(e['inventory_state'])
  if e['verification_status']!=exp:pr.append(f'entry {i} status mapping mismatch')
  se=sm.get(e['element'])
  if not se or se.get('state')!=e['inventory_state'] or se.get('reason')!=e['reason']:pr.append(f'entry {i} source inventory mismatch')
  refs=se.get('evidence_references',[]) if se else []
  pins=e.get('digest_pins')
  if not isinstance(pins,list) or [x.get('path') for x in pins if isinstance(x,dict)]!=refs:pr.append(f'entry {i} pin reference mismatch');continue
  for j,q in enumerate(pins):
   if not isinstance(q,dict) or set(q)!=P:pr.append(f'entry {i} pin {j} exact keys violation');continue
   path=q.get('path')
   rp=ec.pin_read_problems(repo,path) if isinstance(path,str) else ['pin path is not a string']
   if rp:pr.extend(f'entry {i} pin {j}: {m}' for m in rp);continue
   if not (repo/path).is_file():
    if q.get('sha256') is not None or q.get('byte_count') is not None:pr.append(f'entry {i} pin {j} missing artifact must stay unpinned')
   else:
    b=(repo/path).read_bytes()
    if hashlib.sha256(b).hexdigest()!=q.get('sha256') or len(b)!=q.get('byte_count'):pr.append(f'entry {i} pin {j} digest drift')
 if sorted(e.get('element') for e in entries if isinstance(e,dict))!=sorted(sm):pr.append('entry set differs from source inventory')
 if 'no tag recommendation' not in d.get('boundary','') or 'decision remains with the user' not in d.get('boundary',''):pr.append('boundary insufficient')
 return {'schema':'mumei-audit-consumer-pilot.v074-tag-decision-evidence-index-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'entries':len(entries),'verified':counts['verified'],'partial':counts['partial'],'not_established':counts['not_established']},'boundary':'decision-support evidence index validation only; no tag recommendation or outcome-quality evidence'}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
