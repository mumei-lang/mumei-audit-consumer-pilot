#!/usr/bin/env python3
import argparse,hashlib,json
from pathlib import Path
S='mumei-audit-consumer-pilot.callee-precondition-recheck/v0';R=Path('evidence/callee-precondition-recheck')
def strict_bytes(b):
 def h(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(b.decode(),object_pairs_hook=h)
def strict(p):return strict_bytes(p.read_bytes())
def sha(b):return hashlib.sha256(b).hexdigest()
def exact(a,b):
 if type(a) is not type(b):return False
 if isinstance(a,dict):return a.keys()==b.keys() and all(exact(a[k],b[k]) for k in a)
 if isinstance(a,list):return len(a)==len(b) and all(exact(x,y) for x,y in zip(a,b))
 return a==b
def compute(repo):
 root=repo/R;problems=[];pin={}
 for line in (root/'CONSUMER_PINLIST.sha256').read_text().splitlines():
  h,b,rel=line.split(maxsplit=2)
  if rel in pin:problems.append('duplicate consumer pinlist entry '+rel)
  pin[rel]=(h,int(b))
 actual={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p.name!='CONSUMER_PINLIST.sha256'}
 if set(pin)!=actual:problems.append('consumer pinlist file set mismatch')
 for rel,(h,b) in pin.items():
  q=root/rel
  if not q.is_file() or sha(q.read_bytes())!=h or len(q.read_bytes())!=b:problems.append('consumer pinlist mismatch '+rel)
 rb=(root/'callee-precondition-discharge-replay.json').read_bytes();doc=(root/'2026-12-06-callee-precondition-discharge-check.md').read_bytes();patch=(root/'demo-785.patch').read_bytes();data=strict_bytes(rb)
 arms={};scoped={'both_right','false_positive'}
 for arm,rows in sorted(data.items()):
  rs=[r for r in rows if r.get('id')=='RS01-D05'];risk=[r for r in rows if r.get('verdict')=='callee-precondition-risk'];scoped_false=[r for r in risk if r.get('bucket') in scoped and r.get('fixed')!='refuted']
  arms[arm]={'rows':len(rows),'unique_ids_per_round':all(len({r.get('id') for r in rows if r.get('round')==n})==len([r for r in rows if r.get('round')==n]) for n in range(1,6)),'unique_case_counts_by_round':{str(n):len({r.get('id') for r in rows if r.get('round')==n}) for n in range(1,6)},'complete_71_cases_per_round':all(len({r.get('id') for r in rows if r.get('round')==n})==71 for n in range(1,6)),'rs01d05_risk_rounds':sorted(r['round'] for r in rs if r.get('verdict')=='callee-precondition-risk'),'rs01d05_fixed_on_risk':sorted({r.get('fixed') for r in rs if r.get('verdict')=='callee-precondition-risk'}),'risk_rows':len(risk),'scoped_false_alarm_rows':len(scoped_false)}
 checks={'replay_digest':sha(rb)=='5e450a9e91222850c35bd073f4c3c6e9ff01f606705fa49ebc75f64a3a2ac12c','replay_bytes':len(rb)==173884,'doc_digest':sha(doc)=='db58c2af767753488d9b67bc355e5d90a9db25fe80d1de2763bd851b25940d6f','patch_digest':sha(patch)=='873501959fc9256dd3cb468a9369e45ccc4f1e1613c495268437316a8c0e4c58','arm_set':sorted(data)==['first-A','first-B','rep-A','rep-B'],'row_counts':{k:v['rows'] for k,v in arms.items()}=={'first-A':355,'first-B':354,'rep-A':355,'rep-B':354},'rep_b_detection_5of5':arms['rep-B']['rs01d05_risk_rounds']==[1,2,3,4,5] and arms['rep-B']['rs01d05_fixed_on_risk']==['refuted'],'first_b_detection_5of5':arms['first-B']['rs01d05_risk_rounds']==[1,2,3,4,5] and arms['first-B']['rs01d05_fixed_on_risk']==['refuted'],'rep_a_rounds4_5_risk':arms['rep-A']['rs01d05_risk_rounds']==[4,5],'first_a_no_risk':arms['first-A']['risk_rows']==0,'scoped_false_alarms_zero':sum(x['scoped_false_alarm_rows'] for x in arms.values())==0}
 if not all(checks.values()):problems.append('callee-precondition replay recomputation mismatch')
 result={'schema':S,'producer_patch':{'merge_commit':'a02ccac0','sha256':sha(patch),'bytes':len(patch)},'checks':checks,'arms':arms,'coverage_7of71':{'status':'not_byte_established','reason':'replay rows contain only round/id/verdict/fixed/bucket and no applicable-call marker from which the 7/71 structural coverage numerator can be recomputed'},'producer_doc_claims':{'case_rows_354_per_arm_per_run_consistent':False,'observed_rows_per_arm':{k:v['rows'] for k,v in arms.items()},'note':'rep-A and first-A contain 355 rows, while rep-B and first-B contain 354 rows'},'zero_false_alarm_scope':'established only for risk rows in producer buckets both_right/false_positive; rep-A risk rows are bucket other and outside that scoped claim','boundary':'independent byte and replay-row recomputation only; never implementation correctness, guardrail adequacy, precision, recall, false-alarm-zero outside the explicit row scope, approval, productivity, or outcome-quality evidence'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.callee-precondition-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'checks':sum(e['checks'].values()),'coverage_7of71':e['coverage_7of71']['status']},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
