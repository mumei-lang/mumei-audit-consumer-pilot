#!/usr/bin/env python3
import argparse,hashlib,json
from pathlib import Path
S='mumei-audit-consumer-pilot.v074-readiness-inventory-drift-pins/v0';ROOT={'schema','inventory_path','pins','boundary'};PIN={'path','sha256','byte_count'}
def strict(p):
 def pairs(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=pairs)
def validate(repo,p):
 pr=[]
 try:d=strict(p)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 if set(d)!=ROOT:pr.append('exact root keys violation')
 if d.get('schema')!=S:pr.append('schema mismatch')
 ip=d.get('inventory_path');inv=[]
 if not isinstance(ip,str) or not (repo/ip).is_file():pr.append('inventory missing')
 else:
  try:
   x=strict(repo/ip);inv=sorted({r for e in x.get('entries',[]) for r in e.get('evidence_references',[])})
  except Exception:pr.append('inventory unreadable')
 pins=d.get('pins')
 if not isinstance(pins,list):pr.append('pins not list');pins=[]
 seen=[]
 for i,a in enumerate(pins):
  if not isinstance(a,dict) or set(a)!=PIN:pr.append(f'pin {i} exact keys violation');continue
  path=a.get('path');safe=isinstance(path,str) and path and not Path(path).is_absolute() and '..' not in Path(path).parts
  if not safe:pr.append(f'pin {i} unsafe');continue
  seen.append(path)
  if not (repo/path).is_file():
   if a.get('sha256') is not None or a.get('byte_count') is not None:pr.append(f'pin {i} missing artifact must stay unpinned')
  else:
   b=(repo/path).read_bytes()
   if hashlib.sha256(b).hexdigest()!=a.get('sha256') or len(b)!=a.get('byte_count'):pr.append(f'pin {i} digest drift: {path}')
 if sorted(seen)!=inv:pr.append('pin set differs from inventory evidence references')
 if 'never correctness' not in str(d.get('boundary')):pr.append('boundary insufficient')
 return {'schema':'mumei-audit-consumer-pilot.v074-readiness-inventory-drift-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'pins':len(pins),'inventory_references':len(inv)},'boundary':'evidence reference drift detection only; never correctness or outcome-quality evidence'}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
