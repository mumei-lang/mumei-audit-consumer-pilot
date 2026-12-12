#!/usr/bin/env python3
import argparse
import hashlib
import json
import re
from pathlib import Path

try:
 import evidence_containment as ec
except ImportError:
 import sys as _sysc
 _sysc.path.insert(0,str(Path(__file__).resolve().parent))
 import evidence_containment as ec
S='mumei-audit-consumer-pilot.benchmark-baseline-precheck/v0';ROOT={'schema','source_pin','lane_c_llm','contract_benchmark','planted_defect_precheck','boundary'};LC={'detected','detected_total','fixed_specimens_with_alarms','fixed_specimens_total','fixed_false_alarms','source_consistency'};CB={'false_acceptance_mean_per_71','false_acceptance_runs','source_consistency'};PD={'status','reason'}
def strict_bytes(b):
 def h(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(b.decode(),object_pairs_hook=h)
def strict(p):return strict_bytes(p.read_bytes())
def sha(p):b=p.read_bytes();return hashlib.sha256(b).hexdigest(),len(b)
def compute(repo):
 base=repo/'evidence/benchmark-recheck-preparation'
 problems=[]
 contam=[]
 if ec.bundle_entry_gate(base,'bundle',contam):
  raise ValueError('bundle contamination — never read: '+'; '.join(contam[:3]))
 plp=ec.pinlist_read_closure(base)
 if plp:raise ValueError('pinlist unreadable fail-closed: '+'; '.join(plp))
 pin=strict(base/'PINNED_SOURCE.json');pin_paths=[x['path'] for x in pin['files']]
 if len(pin_paths)!=len(set(pin_paths)):problems.append('duplicate pinned source path')
 by={x['path']:x for x in pin['files']}
 for path,x in by.items():
  p=base/path
  erp=ec.pin_read_problems(base,path)
  if erp:problems.extend(erp);continue
  if not p.is_file():problems.append(f'missing vendored file {path}');continue
  h,n=sha(p)
  if h!=x['sha256'] or n!=x['byte_count']:problems.append(f'digest drift {path}')
 audit=(base/'producer-docs/AUDIT_SUMMARY_WITH_LLM.md').read_text();readme=(base/'producer-docs/specimens-README.md').read_text();bench=(base/'producer-docs/BENCHMARKS.md').read_text()
 total=re.search(r'^\| \*\*Total\*\* \| \*\*171\*\* \| \*\*(\d+)\*\* \| \*\*53\*\* \| \*\*106\*\* \|',audit,re.MULTILINE)
 fixed=re.search(r'^\| \*\*Total\*\* \| \*\*171\*\* \| \*\*212\*\* \| \*\*1\*\* \| \*\*(\d+)\*\* \| \*\*28\*\* \|',audit,re.MULTILINE)
 detected=int(total.group(1)) if total else -1;alarms=int(fixed.group(1)) if fixed else -1
 consistency=detected==12 and alarms==211 and '12/171 (7.0%)' in bench and '211 alarms' in bench and '| **Total** | **171** | **37/171 (22%)** | **50/171 (29%)** | **12/171 (7%)** | **65/171 (38%)** |' in readme and '211 legacy false alarms' in readme
 raw=strict(base/'producer-results/llm-contract-openai__gpt-6-luna.json');runs=[sum(1 for x in run if x['buggy']['outcome']=='proven') for run in raw['runs']]
 mean=sum(runs)/len(runs) if runs else -1
 cbcons=runs==[5,4,4] and abs(mean-(13/3))<1e-9 and '| mumei + LLM contract (LLM writes the contract, reference ports) | openai/gpt-6-luna | 3 | 61 (61–62) / 71 | 55 / 71 | 50 (49–51) | 4 (4–5) |' in (base/'producer-docs/RESULTS.md').read_text()
 return problems,{'detected':detected,'detected_total':171,'fixed_specimens_with_alarms':16,'fixed_specimens_total':16,'fixed_false_alarms':alarms,'source_consistency':consistency},{'false_acceptance_mean_per_71':mean,'false_acceptance_runs':runs,'source_consistency':cbcons}
def validate(repo,p):
 pr=[]
 try:d=strict(p)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 if set(d)!=ROOT:pr.append('exact root keys violation')
 if d.get('schema')!=S:pr.append('schema mismatch')
 try:ip,lce,cbe=compute(repo)
 except Exception as e:return {'outcome':'not_established','problems':[f'vendored baseline unreadable: {type(e).__name__}']}
 pr.extend(ip)
 if d.get('source_pin')!='evidence/benchmark-recheck-preparation/PINNED_SOURCE.json':pr.append('source pin path mismatch')
 if d.get('lane_c_llm')!=lce:pr.append('lane c llm recomputation mismatch')
 if d.get('contract_benchmark')!=cbe:pr.append('contract benchmark recomputation mismatch')
 pd=d.get('planted_defect_precheck')
 if not isinstance(pd,dict) or set(pd)!=PD:pr.append('planted defect precheck exact keys violation')
 elif pd.get('status')!='not_established' or 'full specimen corpus bytes are not vendored' not in pd.get('reason',''):pr.append('planted defect precheck must remain not_established')
 if 'never measurement truth' not in d.get('boundary',''):pr.append('boundary insufficient')
 inv={'lane_c_detected':lce['detected'],'lane_c_false_alarms':lce['fixed_false_alarms'],'contract_false_acceptance_mean':cbe['false_acceptance_mean_per_71'],'planted_defect_precheck':'not_established'}
 return {'schema':'mumei-audit-consumer-pilot.benchmark-baseline-precheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':inv,'boundary':'baseline consistency validation only; never measurement truth, detection quality, correctness, or outcome-quality evidence'}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
