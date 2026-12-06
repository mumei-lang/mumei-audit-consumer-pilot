#!/usr/bin/env python3
import argparse,hashlib,json
from pathlib import Path
S='mumei-audit-consumer-pilot.antecedent-vacuity-recheck/v0';R=Path('evidence/antecedent-vacuity-recheck')
def strict(p):
 def hook(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=hook)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def exact(a,b):
 if type(a) is not type(b):return False
 if isinstance(a,dict):return a.keys()==b.keys() and all(exact(a[k],b[k]) for k in a)
 if isinstance(a,list):return len(a)==len(b) and all(exact(x,y) for x,y in zip(a,b))
 return a==b
def compute(repo):
 root=repo/R;problems=[]
 pin={x.split(maxsplit=2)[2]:(x.split()[0],int(x.split()[1])) for x in (root/'CONSUMER_PINLIST.sha256').read_text().splitlines()}
 actual={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p.name!='CONSUMER_PINLIST.sha256'}
 if set(pin)!=actual:problems.append('consumer pinlist file set mismatch')
 for rel,(h,b) in pin.items():
  p=root/rel
  if not p.is_file() or sha(p)!=h or len(p.read_bytes())!=b:problems.append('consumer pinlist mismatch '+rel)
 expected_pins={'1':('c24a0396f2c20f09faa28d2a97f0ba2c947c1a5f43c3bd5fe39440d4f7acde32',23458),'2':('24e9b61aa3b6ca608755fbc5c6a6056e47ea9fb3a2846816a79838c7858ac8f7',32727),'3':('0e53436a1fd3c09dfb3861efed2e7e69602d67fac3de3135cefcec3c007c0231',29279),'4':('c5481d5420683505c1beb35ebd3727c243b9b71d0bb11979b216fa153521faad',27477),'5':('b42b53ecdc1fe5a52b51edba9b8e4601b883bf03c0c7dfb0101bb0982d1f1298',29904)}
 rounds={}
 for r in range(1,6):
  p=root/f'round{r}-armB.json';x=strict(p);cases={c['id']:c for c in x['cases']};per={i:(c.get('per_operator') or {}).get('antecedent-vacuity',{'killed':0,'survived':0,'invalid':0}) for i,c in cases.items()}
  rounds[str(r)]={'sha256':sha(p),'bytes':len(p.read_bytes()),'producer_pin_match':(sha(p),len(p.read_bytes()))==expected_pins[str(r)],'cases':len(x['cases']),'schema':x.get('schema'),'report_only':x.get('report_only'),'known_cases':{i:per.get(i,{'killed':0,'survived':0,'invalid':0}) for i in ['PY03-D05','PY04-D10','SOL03-D02'] if i in per},'both_right_survivors':sorted(i for i,c in cases.items() if c.get('outcome_bucket')=='both_right' and per[i]['survived']>0),'total_antecedent_survived':sum(v['survived'] for v in per.values())}
  if not rounds[str(r)]['producer_pin_match'] or x.get('schema')!='mumei-demo.negative-domain-mutation-sensitivity/v0' or x.get('report_only') is not True:problems.append('round artifact mismatch '+str(r))
 doc=(root/'producer-report.md').read_text();claims={'py04_detected_rounds_3_5':'detected both rounds' in doc and rounds['3']['known_cases']['PY04-D10']['survived']==1 and rounds['5']['known_cases']['PY04-D10']['survived']==1,'sol03_round4_structurally_not_applicable':rounds['4']['known_cases']['SOL03-D02']['survived']==0 and rounds['4']['known_cases']['SOL03-D02']['killed']==0,'py03_round3_two_survived_round5_one':rounds['3']['known_cases']['PY03-D05']['survived']==2 and rounds['5']['known_cases']['PY03-D05']['survived']==1,'structural_blindness_disclosed':'structurally blind' in doc,'false_positive_cases':sorted(set().union(*[set(rounds[str(r)]['both_right_survivors']) for r in range(1,6)]))}
 expected_fp=['GO01-D02','GO01-D03','GO01-D07','GO02-D03']
 if claims['false_positive_cases']!=expected_fp or not all(claims[k] for k in claims if k!='false_positive_cases'):problems.append('producer claim recomputation mismatch')
 result={'schema':S,'producer_patch':{'merge_commit':'5eb94d7a526e1756a47b3b8603750dc204bcfa63','sha256':sha(root/'demo-777.patch'),'bytes':len((root/'demo-777.patch').read_bytes())},'rounds':rounds,'claim_recomputation':claims,'independent_boundary':{'operator_implementation_correctness':'not_established: consumer validates report rows and byte pins only, without executing or trusting producer mutation machinery','mutation_sensitivity_semantics':'not_established as semantic equivalence or correctness evidence','completeness':'not established; producer structural blindness boundary is independently visible in rows'},'boundary':'independent byte/row recomputation only; never implementation correctness, mutation completeness, semantic equivalence, prompt adequacy, approval, productivity, or outcome-quality evidence'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.antecedent-vacuity-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'rounds':len(e['rounds']),'false_positive_cases':e['claim_recomputation']['false_positive_cases'],'total_antecedent_survived':sum(x['total_antecedent_survived'] for x in e['rounds'].values())},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
