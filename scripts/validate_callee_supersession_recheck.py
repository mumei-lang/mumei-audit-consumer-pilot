#!/usr/bin/env python3
import argparse,hashlib,json
from pathlib import Path
S='mumei-audit-consumer-pilot.callee-supersession-recheck/v0';R=Path('evidence/callee-supersession-recheck')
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
 rb=(root/'callee-precondition-discharge-replay.json').read_bytes();doc=(root/'2026-12-06-callee-precondition-discharge-check.md').read_bytes();correction=(root/'2026-12-06-correction-discharge-coverage.md').read_bytes();p787=(root/'demo-787.patch').read_bytes();p788=(root/'demo-788.patch').read_bytes();ab=(root/'callee-precondition-applicability.json').read_bytes();data=strict_bytes(rb);app=strict_bytes(ab)
 arms={};scoped={'both_right','false_positive'}
 for arm,rows in sorted(data.items()):
  rs=[r for r in rows if r.get('id')=='RS01-D05'];risk=[r for r in rows if r.get('verdict')=='callee-precondition-risk'];scoped_false=[r for r in risk if r.get('bucket') in scoped and r.get('fixed')!='refuted']
  arms[arm]={'rows':len(rows),'unique_ids_per_round':all(len({r.get('id') for r in rows if r.get('round')==n})==len([r for r in rows if r.get('round')==n]) for n in range(1,6)),'unique_case_counts_by_round':{str(n):len({r.get('id') for r in rows if r.get('round')==n}) for n in range(1,6)},'complete_71_cases_per_round':all(len({r.get('id') for r in rows if r.get('round')==n})==71 for n in range(1,6)),'rs01d05_risk_rounds':sorted(r['round'] for r in rs if r.get('verdict')=='callee-precondition-risk'),'rs01d05_fixed_on_risk':sorted({r.get('fixed') for r in rs if r.get('verdict')=='callee-precondition-risk'}),'risk_rows':len(risk),'scoped_false_alarm_rows':len(scoped_false)}
 checks={'replay_digest':sha(rb)=='7ff6cb9cbdfd1441443b2764728c24cebd9cf142a11de7b68b0eaef557e6ae61','replay_bytes':len(rb)==180774,'doc_digest':sha(doc)=='7f344d5baa5b8b7de4f523197368a5576109a153addb69aaf16f1ffe703b9c11','correction_digest':sha(correction)=='4b8569ce95aa829f1bef71364d694c12c4aba456122cb43d7fe8a1e23385566a','patch787_digest':sha(p787)=='efb51ceee9b5558158730ea85bd0d9538d9250da0ed16df5f3008ce306ae822c','patch788_digest':sha(p788)=='de8f5e371198bf53f73d34985c5b5486494f295cc34f37fac8334f32b77c77e6','applicability_digest':sha(ab)=='b69145630f1a710f4ebb667c2928165c2701571fc341a6c796b122b6a966dc49','applicability_bytes':len(ab)==6724,'coverage_exact_7of71':app['applicable_cases']==7 and app['total_cases']==71 and sum(bool(c.get('applicable')) for c in app['cases'])==7 and len(app['cases'])==71,'rs01d05_applicable':next(c for c in app['cases'] if c['id']=='RS01-D05')['applicable'] is True,'arm_set':sorted(data)==['first-A','first-B','rep-A','rep-B'],'row_counts_corrected':{k:v['rows'] for k,v in arms.items()}=={'first-A':355,'first-B':354,'rep-A':355,'rep-B':354},'b_round3_70_unique_cases':arms['rep-B']['unique_case_counts_by_round']['3']==70 and arms['first-B']['unique_case_counts_by_round']['3']==70,'rep_b_detection_5of5':arms['rep-B']['rs01d05_risk_rounds']==[1,2,3,4,5] and arms['rep-B']['rs01d05_fixed_on_risk']==['refuted'],'first_b_detection_5of5':arms['first-B']['rs01d05_risk_rounds']==[1,2,3,4,5] and arms['first-B']['rs01d05_fixed_on_risk']==['refuted'],'rep_a_rounds4_5_risk':arms['rep-A']['rs01d05_risk_rounds']==[4,5],'first_a_no_risk':arms['first-A']['risk_rows']==0,'verdict_vocabulary_exact':sorted({r.get('verdict') for rows in data.values() for r in rows})==['callee-precondition-risk','discharged','not_established'],'not_established_row_counts':{k:sum(r.get('verdict')=='not_established' for r in rows) for k,rows in data.items()}=={'first-A':345,'first-B':344,'rep-A':345,'rep-B':344},'scoped_false_alarms_zero':sum(x['scoped_false_alarm_rows'] for x in arms.values())==0}
 if not all(checks.values()):problems.append('callee-precondition replay recomputation mismatch')
 result={'schema':S,'producer_patches':{'787':{'merge_commit':'ea9095b6','sha256':sha(p787),'bytes':len(p787)},'788':{'merge_commit':'b841dc45','sha256':sha(p788),'bytes':len(p788)}},'checks':checks,'arms':arms,'coverage_7of71':{'status':'byte_established','applicable_cases':app['applicable_cases'],'total_cases':app['total_cases'],'true_marker_count':sum(bool(c.get('applicable')) for c in app['cases']),'rs01d05_applicable':next(c for c in app['cases'] if c['id']=='RS01-D05')['applicable']},'zero_false_alarm_scope':'established only for risk rows in producer buckets both_right/false_positive; rep-A risk rows are bucket other and outside that scoped claim','boundary':'independent byte and replay-row recomputation only; never implementation correctness, guardrail adequacy, precision, recall, false-alarm-zero outside the explicit row scope, approval, productivity, or outcome-quality evidence'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 outcome='verified' if not pr else 'not_established';coverage=e['coverage_7of71']['status'] if outcome=='verified' else 'not_established'
 return {'schema':'mumei-audit-consumer-pilot.callee-supersession-recheck-validation/v0','outcome':outcome,'problems':pr,'inventory':{'checks':sum(e['checks'].values()),'coverage_7of71':coverage},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
