#!/usr/bin/env python3
import argparse,hashlib,json
from pathlib import Path
S='mumei-audit-consumer-pilot.encoding-risk-recheck/v0';R=Path('evidence/encoding-risk-recheck')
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
 rb=(root/'ensures-encoding-replay.json').read_bytes();doc=(root/'2026-12-06-ensures-arithmetic-encoding-check.md').read_bytes();patch=(root/'demo-789.patch').read_bytes();data=strict_bytes(rb)
 arms={}
 for arm,rows in sorted(data.items()):
  risk=[r for r in rows if r.get('verdict')=='arithmetic-encoding-risk'];arms[arm]={'rows':len(rows),'risk_rows':len(risk),'fixed_counts':{x:sum(r.get('fixed')==x for r in risk) for x in ['refuted','proven','inconclusive']},'all_rows_fixed_counts':{x:sum(r.get('fixed')==x for r in rows) for x in ['refuted','proven','inconclusive']},'target_rounds':{t:sorted({r['round'] for r in risk if r['id']==t}) for t in ['TS02-D05','RS03-D01']},'unique_ids_per_round':all(len({r.get('id') for r in rows if r.get('round')==n})==len([r for r in rows if r.get('round')==n]) for n in range(1,6)),'verdicts':sorted({r.get('verdict') for r in rows})}
 checks={'replay_digest':sha(rb)=='8474b3c6b49574be6f4e0b2daad3e3e4f76f4feff4cce5c6150bc29240da6278','replay_bytes':len(rb)==201016,'doc_digest':sha(doc)=='6627a29b2e7ff509d8600560e879bc7e94e33cce9518b265624d7871bad427d0','patch_digest':sha(patch)=='5ac104e58122faf5eaaf29c2cbd8f8918f6c24a3a59c90998b4aa1cb4f630e46','patch_bytes':len(patch)==230647,'arm_set':sorted(data)==['first-A','first-B','rep-A','rep-B'],'all_rows_355':all(x['rows']==355 for x in arms.values()),'rep_b_counts_exact':arms['rep-B']['risk_rows']==53 and arms['rep-B']['fixed_counts']=={'refuted':21,'proven':31,'inconclusive':1},'rep_b_targets_detected':arms['rep-B']['target_rounds']['TS02-D05']==[1,4] and arms['rep-B']['target_rounds']['RS03-D01']==[1,2,3,4,5],'first_b_targets_detected':arms['first-B']['target_rounds']['TS02-D05']==[4] and arms['first-B']['target_rounds']['RS03-D01']==[1,2,3,4,5],'a_arms_ts02_absent':not arms['rep-A']['target_rounds']['TS02-D05'] and not arms['first-A']['target_rounds']['TS02-D05'],'verdicts_total':all(x['verdicts']==['arithmetic-encoding-risk','clean'] for x in arms.values())}
 if not all(checks.values()):problems.append('encoding-risk replay recomputation mismatch')
 result={'schema':S,'producer_patch':{'merge_commit':'e8f3f282','sha256':sha(patch),'bytes':len(patch)},'checks':checks,'arms':arms,'producer_claim_assessment':{'rep_b_claim_consistent':checks['rep_b_counts_exact'],'checker_unevaluated_rows_zero':checks['verdicts_total'],'risk_fixed_inconclusive_rows':sum(x['fixed_counts']['inconclusive'] for x in arms.values()),'all_rows_fixed_inconclusive_rows':sum(x['all_rows_fixed_counts']['inconclusive'] for x in arms.values()),'note':'fixed=inconclusive is a fixed-side proof outcome, not an unevaluated checker row'},'boundary':'independent byte and replay-row recomputation only; never implementation correctness, encoding-risk validity, false-alarm quality, guardrail adequacy, approval, productivity, or outcome-quality evidence'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.encoding-risk-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'checks':sum(e['checks'].values()),'arm_count':len(e['arms'])},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
