#!/usr/bin/env python3
import argparse,hashlib,json
from pathlib import Path
try:
 import evidence_containment as ecm
except ImportError:
 import sys as _sysc
 _sysc.path.insert(0,str(Path(__file__).resolve().parent))
 import evidence_containment as ecm
S='mumei-audit-consumer-pilot.evidence-join-longitudinal-matrix/v0';ROOT={'schema','rows','boundary'};R={'join_id','path','sha256','byte_count','established_edges','unresolved','blocking_unresolved','edge_count'}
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
 rows=d.get('rows')
 if not isinstance(rows,list) or not rows:pr.append('rows missing');rows=[]
 total={'established_edges':0,'unresolved':0,'blocking_unresolved':0}
 for i,r in enumerate(rows):
  if not isinstance(r,dict) or set(r)!=R:pr.append(f'row {i} exact keys violation');continue
  path=r.get('path')
  rp=ecm.pin_read_problems(repo,path) if isinstance(path,str) else ['pin path is not a string']
  if rp:pr.extend(f'row {i}: {m}' for m in rp);continue
  if not (repo/path).is_file():pr.append(f'row {i} missing or unsafe');continue
  b=(repo/path).read_bytes()
  if hashlib.sha256(b).hexdigest()!=r.get('sha256') or len(b)!=r.get('byte_count'):pr.append(f'row {i} digest drift')
  try:j=strict(repo/path)
  except Exception:pr.append(f'row {i} join unreadable');continue
  ee=sum(1 for e in j.get('edges',[]) if isinstance(e,dict) and e.get('establishment')=='established');un=len(j.get('unresolved',[]));bl=sum(1 for u in j.get('unresolved',[]) if isinstance(u,dict) and u.get('blocking') is True);ec=len(j.get('edges',[]))
  if (ee,un,bl,ec)!=(r.get('established_edges'),r.get('unresolved'),r.get('blocking_unresolved'),r.get('edge_count')):pr.append(f'row {i} aggregate mismatch')
  total['established_edges']+=ee;total['unresolved']+=un;total['blocking_unresolved']+=bl
 if 'no interpretation' not in d.get('boundary',''):pr.append('boundary insufficient')
 total['rows']=len(rows)
 return {'schema':'mumei-audit-consumer-pilot.evidence-join-longitudinal-matrix-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':total,'boundary':'aggregate validation only; no interpretation or outcome-quality evidence'}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
