#!/usr/bin/env python3
import argparse,hashlib,json
from pathlib import Path
try:
 import evidence_containment as ec
except ImportError:
 import sys as _sysc
 _sysc.path.insert(0,str(Path(__file__).resolve().parent))
 import evidence_containment as ec
S='mumei-audit-consumer-pilot.adoption-noise-threshold-preregistration/v0';OUT='mumei-audit-consumer-pilot.adoption-noise-threshold-preregistration-validation/v0'
ROOT={'schema','created_before_evaluation_use','metric_thresholds','baseline_distribution','evaluation_exclusion','modification_policy','boundary'}
BD={'artifacts','frozen'};BA={'path','sha256','byte_count'};EX={'baseline_observations','evaluation_observations','disjointness_rule'}
def strict(p):
 def pairs(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError('non-finite')))
def validate(repo,p):
 pr=[]
 try:d=strict(p)
 except Exception:return out(['strict json unreadable'])
 if set(d)!=ROOT:pr.append('exact root keys violation')
 if d.get('schema')!=S:pr.append('schema mismatch')
 if d.get('created_before_evaluation_use') is not True:pr.append('created_before_evaluation_use must be true')
 if d.get('metric_thresholds')!=[]:pr.append('numeric thresholds must remain unset in structural phase')
 bd=d.get('baseline_distribution')
 if not isinstance(bd,dict) or set(bd)!=BD:pr.append('baseline distribution exact keys violation');bd={}
 arts=bd.get('artifacts') if isinstance(bd.get('artifacts'),list) else []
 if bd.get('frozen') is not True or not arts:pr.append('baseline distribution must be frozen and non-empty')
 for i,a in enumerate(arts):
  if not isinstance(a,dict) or set(a)!=BA:pr.append(f'baseline artifact {i} exact keys violation');continue
  path=a.get('path')
  rp=ec.pin_read_problems(repo,path) if isinstance(path,str) else ['pin path is not a string']
  if rp:pr.extend(f'baseline artifact {i}: {m}' for m in rp);continue
  if not (repo/path).is_file():pr.append(f'baseline artifact {i} missing or unsafe');continue
  b=(repo/path).read_bytes()
  if hashlib.sha256(b).hexdigest()!=a.get('sha256') or len(b)!=a.get('byte_count'):pr.append(f'baseline artifact {i} digest mismatch')
 ex=d.get('evaluation_exclusion')
 if not isinstance(ex,dict) or set(ex)!=EX:pr.append('evaluation exclusion exact keys violation');ex={}
 base=ex.get('baseline_observations');ev=ex.get('evaluation_observations')
 if not isinstance(base,list) or not all(isinstance(x,str) for x in base) or len(set(base))!=len(base):pr.append('baseline observations invalid')
 if not isinstance(ev,list) or not all(isinstance(x,str) for x in ev) or len(set(ev))!=len(ev):pr.append('evaluation observations invalid')
 if isinstance(base,list) and isinstance(ev,list) and set(base)&set(ev):pr.append('baseline/evaluation observations are not disjoint')
 if 'empty intersection' not in str(ex.get('disjointness_rule')):pr.append('disjointness rule insufficient')
 if 'new versioned artifact' not in str(d.get('modification_policy')) or 'never edits' not in str(d.get('modification_policy')):pr.append('modification policy insufficient')
 b=str(d.get('boundary'))
 if 'no numeric threshold' not in b or 'never correctness' not in b:pr.append('boundary insufficient')
 return out(pr,{'baseline_artifacts':len(arts),'baseline_observations':len(base) if isinstance(base,list) else None,'evaluation_observations':len(ev) if isinstance(ev,list) else None,'thresholds_set':len(d.get('metric_thresholds',[])) if isinstance(d.get('metric_thresholds'),list) else None,'observations_disjoint':isinstance(base,list) and isinstance(ev,list) and not set(base)&set(ev)})
def out(pr,inv=None):
 r={'schema':OUT,'outcome':'verified' if not pr else 'not_established','problems':pr,'boundary':'threshold pre-registration structure only; never correctness, adequacy, adoption success, productivity, semantic equivalence, lane reliability, or outcome-quality evidence'}
 if inv:r['inventory']=inv
 return r
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
