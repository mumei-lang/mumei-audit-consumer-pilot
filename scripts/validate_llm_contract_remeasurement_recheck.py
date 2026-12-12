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
S='mumei-audit-consumer-pilot.llm-contract-remeasurement-recheck/v0';BASE=Path('evidence/benchmark-remeasurement/2026-12-06-llm-contract')
def strict(p):
 def h(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=h)
def outcomes(d,key,run):return [x[key]['outcome'] for x in run]
def cnt(run,outcome,key):return sum(1 for x in run if x[key]['outcome']==outcome)
def freq(d,case):return sum(1 for run in d['runs'] for x in run if x['id']==case and x['buggy']['outcome']=='proven')
def compute(repo):
 root=repo/BASE;problems=[]
 contam=[]
 if ec.bundle_entry_gate(root,'bundle',contam):
  raise ValueError('bundle contamination — never read: '+'; '.join(contam[:3]))
 plp=ec.pinlist_read_closure(root)
 if plp:raise ValueError('pinlist unreadable fail-closed: '+'; '.join(plp))
 pin=strict(root/'PINNED_SOURCE.json')
 pin_paths=[x['path'] for x in pin['files']]
 if len(pin_paths)!=len(set(pin_paths)):problems.append('duplicate pinned source path')
 for x in pin['files']:
  erp=ec.pin_read_problems(root,x['path'])
  if erp:problems.extend(erp);continue
  p=root/x['path'];b=p.read_bytes() if p.is_file() else b''
  if not p.is_file():problems.append('missing '+x['path'])
  elif hashlib.sha256(b).hexdigest()!=x['sha256'] or len(b)!=x['byte_count']:problems.append('digest drift '+x['path'])
 cur=strict(root/'producer-results/llm-contract-openai__gpt-6-luna.json');old=strict(root/'producer-results/baseline-2026-11-30-llm-contract-openai__gpt-6-luna.json');ref=strict(root/'producer-results/mumei.json');ml=strict(root/'producer-results/mumei-llm-openai__gpt-6-luna.json');doc=(root/'producer-docs/2026-12-06-llm-contract-arm-remeasurement.md').read_text()
 def arm(d):
  return {'runs':len(d['runs']),'cases_per_run':[len(r) for r in d['runs']],'false_acceptance':[cnt(r,'proven','buggy') for r in d['runs']],'buggy_refuted':[cnt(r,'refuted','buggy') for r in d['runs']],'fixed_proven':[cnt(r,'proven','fixed') for r in d['runs']],'buggy_inconclusive':[cnt(r,'inconclusive','buggy') for r in d['runs']],'fixed_inconclusive':[cnt(r,'inconclusive','fixed') for r in d['runs']]}
 ca=arm(cur);ba=arm(old);cases=['TS03-D09','PY03-D05','PY04-D10','SOL03-D02','TS03-D05','RS01-D12'];fr={c:{'baseline':freq(old,c),'current':freq(cur,c)} for c in cases}
 mean=sum(ca['false_acceptance'])/len(ca['false_acceptance']);bm=sum(ba['false_acceptance'])/len(ba['false_acceptance'])
 refperfect=len(ref['runs'])==1 and len(ref['runs'][0])==71 and all(x['buggy']['outcome']=='refuted' and x['fixed']['outcome']=='proven' for x in ref['runs'][0])
 rows=sum(len(r) for r in ml['runs']);uniform=all(z['verifier']['commit']=='fb5b4652fe9f80d6159bcbdb1fe71e654f8c31b3' and z['verifier']['version']=='mumei 0.7.3' and z['verifier']['dirty'] is False for z in [cur,ref,ml])
 analysis_consistent=all(s in doc for s in ['4 / 4 / 3 (mean 3.67)','5 / 4 / 4 (mean 4.33)','| RS01-D12 | 0/3 | 1/3 |','213 recorded rows','71 cases, 0 problems'])
 digest_pin='sha256' in doc and 'llm-contract-openai__gpt-6-luna.json' in doc
 return problems,{'schema':S,'pin':{'producer_commit':pin['producer_commit'],'verifier_commit':'fb5b4652fe9f80d6159bcbdb1fe71e654f8c31b3','prompt_hash':cur['prompt_hash'],'digest_pin_in_analysis_doc':digest_pin},'current':ca|{'false_acceptance_mean_per_71':mean},'baseline':ba|{'false_acceptance_mean_per_71':bm},'case_frequency':fr,'rs01_d12_outcomes':{'baseline':[x['buggy']['outcome'] for r in old['runs'] for x in r if x['id']=='RS01-D12'],'current':[x['buggy']['outcome'] for r in cur['runs'] for x in r if x['id']=='RS01-D12']},'cross_arm':{'reference_mumei_perfect_71':refperfect,'mumei_llm_recorded_rows':rows,'uniform_verifier_073':uniform,'check_zero_problems_claim':{'status':'not_independently_executed','reason':'consumer re-check does not execute producer harness; raw rows are structurally consistent'}} ,'analysis_doc_consistency':analysis_consistent,'boundary':'independent aggregation and byte consistency only; never measurement truth, correctness, approval, statistical significance, or outcome-quality evidence'}
def validate(repo,p):
 pr=[]
 try:d=strict(p)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr.extend(ip)
 if d!=e:pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.llm-contract-remeasurement-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'current_false_acceptance':e['current']['false_acceptance'],'baseline_false_acceptance':e['baseline']['false_acceptance'],'rs01_d12_current_frequency':e['case_frequency']['RS01-D12']['current'],'digest_pin_in_analysis_doc':e['pin']['digest_pin_in_analysis_doc']},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
