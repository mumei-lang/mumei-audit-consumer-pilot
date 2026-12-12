#!/usr/bin/env python3
import argparse
import hashlib
import json
from pathlib import Path

try:
 import evidence_containment as ec
except ImportError:
 import sys as _sysc
 _sysc.path.insert(0,str(Path(__file__).resolve().parent))
 import evidence_containment as ec
S='mumei-audit-consumer-pilot.antecedent-correction-recheck/v0';R=Path('evidence/antecedent-correction-recheck');ORIG=Path('evidence/antecedent-exclusion-recheck/antecedent-exclusion-lint-evaluation.json')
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
 root=repo/R;problems=[]
 ec.consumer_pinlist_verify(root,problems)
 # cross-tree binding: the ORIG baseline document lives in the independent
 # antecedent-exclusion evidence tree, so the correction tree's pregate cannot
 # cover it — gate that tree as its own containment root and close the read
 # before any byte of it is consumed
 xtree=repo/ORIG.parent
 xgate=[]
 if ec.bundle_entry_gate(xtree,'exclusion baseline tree',xgate):
  raise ValueError('exclusion baseline tree contamination — zero bytes read: '+'; '.join(xgate[:3]))
 xrp=ec.pin_read_problems(xtree,ORIG.name)
 if xrp:
  raise ValueError('exclusion baseline doc read closure: '+'; '.join(xrp))
 matrixb=(root/'antecedent-exclusion-lint-per-case-matrix.json').read_bytes();doc=(root/'2026-12-06-antecedent-exclusion-lint-evaluation.md').read_bytes();patch=(root/'demo-790.patch').read_bytes();origb=(repo/ORIG).read_bytes();matrix=strict_bytes(matrixb);orig=strict_bytes(origb)
 cases=matrix['cases'];rederived={}
 for ak,a in orig['artifacts'].items():
  for c in a['cases']:rederived.setdefault(c['case_id'],{})[ak]={k:c[k] for k in ['excluding_guards','label','verdict']}
 def target_stats(t):
  rows=cases[t];fa={k:v for k,v in rows.items() if v['label']=='false_acceptance'}
  return {'fa_total':len(fa),'detected':sorted(k for k,v in fa.items() if v['verdict']=='total_exclusion'),'clean':sorted(k for k,v in fa.items() if v['verdict']=='clean'),'rounds':sorted({int(k.split('/round')[1].split('-')[0]) for k,v in fa.items() if v['verdict']=='total_exclusion'})}
 sol=target_stats('SOL03-D02');py=target_stats('PY03-D05');py04=target_stats('PY04-D10');rates=[]
 for ak in orig['artifacts']:
  rows=[v for c in cases.values() if (v:=c.get(ak)) and v['label']=='both_right'];rates.append((sum(v['verdict']=='total_exclusion' for v in rows),len(rows),ak))
 mini=min(rates,key=lambda x:x[0]/x[1]);maxi=max(rates,key=lambda x:x[0]/x[1]);dt=' '.join(doc.decode(errors='replace').split())
 checks={'patch_digest':sha(patch)=='234993815ad72b648e3a40225fa8e99d7dd25fb1e0d5ebd7ccf4aef280f99a6d','patch_bytes':len(patch)==178833,'matrix_digest':sha(matrixb)=='77613aea58b4f29b4c730939cf704d6f3d058aa10239068f4755d1a7e7f23dde','matrix_bytes':len(matrixb)==165250,'doc_digest':sha(doc)=='b4db29142b36d743aa3e2333969e98a1f9a83c5b80c4dbada024a83e5124bdba','doc_bytes':len(doc)==10678,'original_evaluation_digest':sha(origb)=='75deff4ca1dad79cec374fd0631b11ba0955814daa78a2aa2230584fabf491fc','original_evaluation_bytes':len(origb)==584930,'matrix_schema':matrix.get('schema')=='mumei-demo/antecedent-exclusion-lint-per-case-matrix@1','matrix_source':matrix.get('source_evaluation_artifact')=='docs/analysis/evidence/antecedent-exclusion-lint-evaluation.json','matrix_exact_rederivation':exact(cases,rederived),'case_count_71':len(cases)==71,'artifact_count_20':len(orig['artifacts'])==20,'sol03_correction_exact':sol['fa_total']==14 and len(sol['detected'])==9 and sol['clean']==['initial/round1-armA','initial/round1-armB','initial/round4-armA','replication/round4-armA','replication/round4-armB'],'py03_correction_exact':py['fa_total']==19 and py['detected']==['initial/round1-armB','initial/round5-armB','replication/round5-armB'],'py03_round3_absent':3 not in py['rounds'] and py['rounds']==[1,5],'py04_12of12_detected':py04['fa_total']==12 and len(py04['detected'])==12,'both_right_range_exact':mini[:2]==(10,49) and mini[2]=='initial/round2-armB' and maxi[:2]==(16,51) and maxi[2]=='initial/round1-armA','doc_corrected_claims_present':all(x in dt for x in ['14 false_acceptance rows, of which 9','only 3 are detected','20.4% (initial round2-armB, 10/49) to 31.4% (initial round1-armA, 16/51)','Verdict impact']),'matrix_pin_in_doc':'77613aea58b4f29b4c730939cf704d6f3d058aa10239068f4755d1a7e7f23dde' in dt}
 if not all(checks.values()):problems.append('antecedent correction recomputation mismatch')
 result={'schema':S,'producer_patch':{'merge_commit':'f1076be247e3f774a70491ada70d0956a5b1e134','sha256':sha(patch),'bytes':len(patch)},'checks':checks,'corrected_statistics':{'sol03':sol,'py03':py,'py04_detected_fraction':f"{len(py04['detected'])}/{py04['fa_total']}",'both_right_min':{'artifact':mini[2],'fired':mini[0],'rows':mini[1]},'both_right_max':{'artifact':maxi[2],'fired':maxi[0],'rows':maxi[1]}},'inventory':{'case_count':len(cases),'artifact_count':len(orig['artifacts'])},'boundary':'independent byte and aggregate correction recomputation only; never lint correctness, detection adequacy, guardrail approval, defect truth, implementation correctness, productivity, or outcome-quality evidence'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.antecedent-correction-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'checks':sum(e['checks'].values()),'case_count':e['inventory']['case_count'],'artifact_count':e['inventory']['artifact_count']},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
