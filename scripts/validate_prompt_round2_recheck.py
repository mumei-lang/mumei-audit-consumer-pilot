#!/usr/bin/env python3
import argparse,hashlib,json,random
from pathlib import Path
S='mumei-audit-consumer-pilot.prompt-round2-recheck/v0';R=Path('evidence/prompt-round2-recheck');P=R/'producer'
PINS={'round1-armA':('3aa246285314a23e57b103796b013ca67b183aa0cad78bda1523493ec274acb3',183913),'round1-armB':('beee643d5ee1e9f6c0680632fff145df5c46596610deeaa8ea6aa76296e1781c',182790),'round2-armA':('2d96f729fe00eb1f8ca93c2ca6c4d0e792a1260c3b3cdbb6ec732f1499c4b924',176138),'round2-armB':('741e1ef9801b3fb3a51fdae957945f3f8d2ec95d7393649da8df50868ce34a9c',177271),'round3-armA':('8659cf67c74e3fe33bcbc852867d087c937f184d8ef428cbb5e3e8e135afc257',179224),'round3-armB':('ee1d12d81e02c2d7332edb54cd46395a972f4356ab598359f0d264c1c0decde5',177107),'round4-armA':('874e951ff9bc30d53aae8df1bb7eb7872510114e93503bce82f1b51b10d998cf',182674),'round4-armB':('905b70f4dc1b1c32214a559de0e92819755a57d74588e755b0368431b4a716cc',177893),'round5-armA':('8ca9fb67953f20bea93e0294010ffb6859df95e1ff03dc80f55e2332f93a6aa8',181544),'round5-armB':('8e78a84ce7a9077a195d405be4bb599796a4d8b5106edaf558a27099d27aafdf',175961)}
def strict_bytes(b):
 def hook(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(b.decode(),object_pairs_hook=hook)
def strict(p):return strict_bytes(p.read_bytes())
def shab(b):return hashlib.sha256(b).hexdigest()
def sha(p):return shab(p.read_bytes())
def exact(a,b):
 if type(a) is not type(b):return False
 if isinstance(a,dict):return a.keys()==b.keys() and all(exact(a[k],b[k]) for k in a)
 if isinstance(a,list):return len(a)==len(b) and all(exact(x,y) for x,y in zip(a,b))
 return a==b
def boot(diffs):
 r=random.Random(0);xs=[]
 for _ in range(10000):xs.append(sum(r.choice(diffs) for _ in diffs)/len(diffs))
 xs.sort();return [xs[249],xs[9749]]
def rowcounts(x):
 run=x['runs'][0]
 return {'cases':len(run),'false_acceptance':sum(r['buggy']['outcome']=='proven' and r['fixed']['outcome']=='proven' for r in run),'both_right':sum(r['buggy']['outcome']=='refuted' and r['fixed']['outcome']=='proven' for r in run),'false_acceptance_ids':sorted(r['id'] for r in run if r['buggy']['outcome']=='proven' and r['fixed']['outcome']=='proven'),'buggy_proven_fixed_not_proven_ids':sorted(r['id'] for r in run if r['buggy']['outcome']=='proven' and r['fixed']['outcome']!='proven'),'usage_attempts':{str(k):sum(1 for r in run if (r.get('usage') or {}).get('attempts')==k) for k in sorted({(r.get('usage') or {}).get('attempts') for r in run},key=str)},'prompt_hash':x.get('prompt_hash'),'model':x.get('model'),'verifier':x.get('verifier'),'recorded_at':x.get('recorded_at')}
def compute(repo):
 root=repo/R;prod=root/'producer';problems=[];pin={}
 for line in (root/'CONSUMER_PINLIST.sha256').read_text().splitlines():
  h,b,rel=line.split(maxsplit=2)
  if rel in pin:problems.append('duplicate consumer pinlist entry '+rel)
  pin[rel]=(h,int(b))
 actual={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p.name not in {'CONSUMER_PINLIST.sha256','.gitattributes'}}
 if set(pin)!=actual:problems.append('consumer pinlist file set mismatch')
 for rel,(h,b) in pin.items():
  p=root/rel
  if not p.is_file() or sha(p)!=h or len(p.read_bytes())!=b:problems.append('consumer pinlist mismatch '+rel)
 artifact_checks={};rows={}
 for name,(want,wb) in PINS.items():
  p=prod/'artifacts'/(name+'.json');ok=p.is_file() and sha(p)==want and len(p.read_bytes())==wb
  artifact_checks[name]={'sha256':sha(p) if p.is_file() else None,'bytes':len(p.read_bytes()) if p.is_file() else None,'producer_pin_match':ok}
  if not ok:problems.append('artifact pin mismatch '+name)
  rows[name]=rowcounts(strict(p))
 series={}
 for arm,wantp in [('A','e372d5f9471d9762'),('B','2c7a4b1d1b47d493')]:
  rr=[rows[f'round{i}-arm{arm}'] for i in range(1,6)]
  series[arm]={'rounds':rr,'false_acceptance':[x['false_acceptance'] for x in rr],'both_right':[x['both_right'] for x in rr],'false_acceptance_mean':sum(x['false_acceptance'] for x in rr)/5,'both_right_mean':sum(x['both_right'] for x in rr)/5,'all_71_cases':all(x['cases']==71 for x in rr),'all_usage_attempts_one':all(x['usage_attempts']=={'1':71} for x in rr),'prompt_hash_constant':sorted({x['prompt_hash'] for x in rr})==[wantp],'model_constant':sorted({x['model'] for x in rr})==['openai/gpt-6-luna'],'verifier_constant':sorted((x['verifier']['version'],x['verifier']['commit'],x['verifier']['dirty']) for x in rr)==[('mumei 0.7.3','fb5b4652fe9f80d6159bcbdb1fe71e654f8c31b3',False)],'recorded_at':[x['recorded_at'] for x in rr]}
 diffs=[a-b for a,b in zip(series['A']['false_acceptance'],series['B']['false_acceptance'])]
 paired={'differences':diffs,'mean':sum(diffs)/5,'bootstrap_percentile_interval_python_random_seed0':boot(diffs),'both_right_mean_regression':series['A']['both_right_mean']-series['B']['both_right_mean']}
 expected={'A_false_acceptance':[1,3,3,2,2],'B_false_acceptance':[2,2,0,1,2],'A_mean':2.2,'B_mean':1.4,'differences':[-1,1,3,1,0],'paired_mean':0.8,'interval':[-0.4,2.0],'both_right_regression':-2.0}
 consistency={'A_false_acceptance':series['A']['false_acceptance']==expected['A_false_acceptance'],'B_false_acceptance':series['B']['false_acceptance']==expected['B_false_acceptance'],'means':series['A']['false_acceptance_mean']==expected['A_mean'] and series['B']['false_acceptance_mean']==expected['B_mean'],'paired_differences':diffs==expected['differences'],'paired_mean':paired['mean']==expected['paired_mean'],'bootstrap_interval':paired['bootstrap_percentile_interval_python_random_seed0']==expected['interval'],'guardrail_regression':round(paired['both_right_mean_regression'],1)==expected['both_right_regression'],'reading_rule3_interval_includes_zero':paired['bootstrap_percentile_interval_python_random_seed0'][0]<=0<=paired['bootstrap_percentile_interval_python_random_seed0'][1],'guardrail_held':paired['both_right_mean_regression']<=2,'exit_target_not_met_mean':series['B']['false_acceptance_mean']>1,'exit_target_rounds_at_most_one':sum(x<=1 for x in series['B']['false_acceptance'])}
 if not all(v for k,v in consistency.items() if k!='exit_target_rounds_at_most_one') or consistency['exit_target_rounds_at_most_one']!=2:problems.append('producer report recomputation mismatch')
 report=(prod/'docs/2026-12-06-prompt-round2-results.md').read_text();norm=' '.join(report.split());pre=(prod/'docs/2026-12-06-prompt-round2-preregistration.md').read_text();prenorm=' '.join(pre.split())
 report_checks={'headline_values':all(x in norm for x in ['[1, 3, 3, 2, 2]','[2, 2, 0, 1, 2]','[−1, 1, 3, 1, 0]','[−0.4, 2.0]','−2.0']),'rule3_applied':'Rule 3 applies' in norm,'no_fa_reduction_claim':'no such claim is made' in norm,'exit_target_not_met':'not met' in norm and '2 of 5 rounds at ≤ 1' in norm,'vacuity_disclosed':'15/70' in norm and '14/53' in norm,'probe_disclosed':'Provider probe HTTP 200' in norm,'no_void_disclosed':'no void rounds' in norm,'pins_match_report':all(v[0] in report for v in PINS.values())}
 pre_checks={'n5_interleaved':'N = 5 rounds per arm' in prenorm and 'interleaved ABABABABAB' in prenorm,'same_corpus_model_temperature':'Same 71-case corpus' in prenorm and 'temperature 0' in prenorm,'bootstrap_fixed':'10,000 resamples, seed 0' in prenorm,'guardrail_fixed':'mean both_right regression ≤ 2' in prenorm,'secondary_fixed':'antecedent-vacuity mutation discriminator' in prenorm}
 if not all(report_checks.values()) or not all(pre_checks.values()):problems.append('document consistency mismatch')
 patch=root/'demo-794.patch';patchinfo={'present':patch.is_file(),'merge_commit':'0407a371190eae98480ab16edec9c5946827171b','sha256':sha(patch) if patch.is_file() else None,'bytes':len(patch.read_bytes()) if patch.is_file() else None}
 patchinfo['matches_expected']=patchinfo['sha256']=='f682c45001340755cbf2c6c77ea5820979814ddb7117f0156a41a9a7cc934114' and patchinfo['bytes']==1853231
 if not patchinfo['matches_expected']:problems.append('producer patch digest pin mismatch')
 result={'schema':S,'producer_patch':patchinfo,'artifact_pins':artifact_checks,'series':series,'paired':paired,'producer_report_consistency':consistency,'completion':{'artifacts':10,'all_71_cases':series['A']['all_71_cases'] and series['B']['all_71_cases'],'all_usage_attempts_one':series['A']['all_usage_attempts_one'] and series['B']['all_usage_attempts_one'],'void_rounds_in_vendored_artifacts':0},'prompt_and_verifier':{'armA_prompt_constant':series['A']['prompt_hash_constant'],'armB_prompt_constant':series['B']['prompt_hash_constant'],'model_constant':series['A']['model_constant'] and series['B']['model_constant'],'verifier_constant':series['A']['verifier_constant'] and series['B']['verifier_constant']},'not_independently_byte_established':{'provider_probe_http200':'producer_reported_not_independently_byte_established','antecedent_vacuity_survival':'producer_reported_not_independently_byte_established: vendored artifacts lack mutation-evaluation rows/per-operator outputs'},'analysis_doc':report_checks,'preregistration':pre_checks,'boundary':'independent byte pinning, benchmark row aggregation, completion accounting and document consistency only; never measurement truth, implementation correctness, semantic equivalence, causal adequacy, approval, productivity, or outcome-quality evidence'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.prompt-round2-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'artifact_pins':[sum(x['producer_pin_match'] for x in e['artifact_pins'].values()),10],'A_fa':e['series']['A']['false_acceptance'],'B_fa':e['series']['B']['false_acceptance'],'paired_mean':e['paired']['mean'],'interval':e['paired']['bootstrap_percentile_interval_python_random_seed0'],'guardrail_regression':e['paired']['both_right_mean_regression'],'vacuity_survival':e['not_independently_byte_established']['antecedent_vacuity survival' if 'antecedent_vacuity survival' in e['not_independently_byte_established'] else 'antecedent_vacuity_survival']},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
