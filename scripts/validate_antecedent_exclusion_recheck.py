#!/usr/bin/env python3
import argparse,hashlib,json
from pathlib import Path
S='mumei-audit-consumer-pilot.antecedent-exclusion-recheck/v0';R=Path('evidence/antecedent-exclusion-recheck')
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
 eb=(root/'antecedent-exclusion-lint-evaluation.json').read_bytes();doc=(root/'2026-12-06-antecedent-exclusion-lint-evaluation.md').read_bytes();patch=(root/'demo-786.patch').read_bytes();data=strict_bytes(eb)
 recomputed={}
 for key,a in data['artifacts'].items():
  rows=a['cases'];recomputed[key]={'both_right_fired':sorted(r['case_id'] for r in rows if r['label']=='both_right' and r['verdict']=='total_exclusion'),'both_right_total':sum(r['label']=='both_right' for r in rows),'cases':len(rows),'clean':sum(r['verdict']=='clean' for r in rows),'fa_detected':sorted(r['case_id'] for r in rows if r['label']=='false_acceptance' and r['verdict']=='total_exclusion'),'fa_total':sum(r['label']=='false_acceptance' for r in rows),'partial_exclusion':sum(r['verdict']=='partial_exclusion' for r in rows),'total_exclusion':sum(r['verdict']=='total_exclusion' for r in rows)}
 def fa_rows(case):return [(k,r['verdict']) for k,a in data['artifacts'].items() for r in a['cases'] if r['case_id']==case and r['label']=='false_acceptance']
 targets={c:fa_rows(c) for c in ['PY04-D10','SOL03-D02','PY03-D05']};rates={k:round(len(v['both_right_fired'])/v['both_right_total'],3) for k,v in data['summary'].items()}
 checks={'evaluation_digest':sha(eb)=='75deff4ca1dad79cec374fd0631b11ba0955814daa78a2aa2230584fabf491fc','evaluation_bytes':len(eb)==584930,'doc_digest':sha(doc)=='02e5b14783244d491aebda523756ef9ae0737add922de2632b55016da8403ac4','patch_digest':sha(patch)=='c8b133d1a9597f5a7bc7d71a6df9a248abaf0243af67075855ad0c9e45f37fce','patch_bytes':len(patch)==656983,'artifact_count_20':len(data['artifacts'])==20,'summary_recomputation_exact':exact(recomputed,data['summary']),'input_pin_count_20':len(data['input_pins'])==20}
 if not all(checks.values()):problems.append('antecedent-exclusion evaluation recomputation mismatch')
 claim={'py04_detected_in_all_fa_rows':all(v=='total_exclusion' for k,v in targets['PY04-D10']),'sol03_detected_in_all_fa_rows':all(v=='total_exclusion' for k,v in targets['SOL03-D02']),'sol03_clean_fa_rows':[k for k,v in targets['SOL03-D02'] if v!='total_exclusion'],'py03_detected_rows':[k for k,v in targets['PY03-D05'] if v=='total_exclusion'],'py03_detected_rounds':sorted({int(k.split('/round')[1].split('-')[0]) for k,v in targets['PY03-D05'] if v=='total_exclusion'}),'py03_detection_confined_to_doc_rounds_3_5':all(int(k.split('/round')[1].split('-')[0]) in {3,5} for k,v in targets['PY03-D05'] if v=='total_exclusion'),'both_right_fire_rate_range':[min(rates.values()),max(rates.values())]}
 result={'schema':S,'producer_patch':{'merge_commit':'b07bd5fb59a5930c841d9b3c8a9be61d68752ded','sha256':sha(patch),'bytes':len(patch)},'checks':checks,'recomputed_summary':recomputed,'producer_claim_assessment':claim,'boundary':'independent byte and aggregate-row recomputation only; lint/parser correctness, reachability separation, guardrail adequacy, generation-gate suitability, correctness, approval, productivity, and outcome quality are not established'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.antecedent-exclusion-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'checks':sum(e['checks'].values()),'artifact_count':len(e['recomputed_summary'])},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
