#!/usr/bin/env python3
import argparse
import hashlib
import json
import random
import re
from pathlib import Path

try:
 import evidence_containment as ec
except ImportError:
 import sys as _sysc
 _sysc.path.insert(0,str(Path(__file__).resolve().parent))
 import evidence_containment as ec
S='mumei-audit-consumer-pilot.fa-correction-recheck/v0';R=Path('evidence/fa-correction-recheck');P=Path('evidence/prompt-strengthening-recheck/producer')
def strict(p):
 def hook(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=hook)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(p):
 b=p.read_bytes();return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def counts(x,bucket):
 run=x['runs'][0];return sum((r['buggy']['outcome']=='proven' and (not bucket or r['fixed']['outcome']=='proven')) for r in run)
def boot(diffs):
 r=random.Random(0);xs=[]
 for _ in range(10000):xs.append(sum(r.choice(diffs) for _ in diffs)/len(diffs))
 xs.sort();return [round(xs[249],2),round(xs[9749],2)]
def exact(a,b):
 if type(a) is not type(b):return False
 if isinstance(a,dict):return a.keys()==b.keys() and all(exact(a[k],b[k]) for k in a)
 if isinstance(a,list):return len(a)==len(b) and all(exact(x,y) for x,y in zip(a,b))
 return a==b
REP_EXP={'round1-armA':'6444353c8cf504c97fd88a1fb5d41243e11218ab601eb1adf87ae9ddf02b0cd5','round1-armB':'0c06bbdb0fb7c158fb1e9465ea66327d9b0ad0a76b0f5f63b46f134e058663b1','round2-armA':'178b22e5c095edc750e476cbc268a5a29f5fdbf135ebb87e602222074b44adbd','round2-armB':'85e553e87bea487891ddeca7e73757dac06bb857bb24624827044d253f565c4c','round3-armA':'b49492c15f06f1661a6f252a71079087b8599a05f5233106a068ebfbd53933a1','round3-armB':'376d292c523b4ad7287ba35f8473f4016ca4e1d21e4caeec1c4397baf2b77568','round4-armA':'792eec5f68031bdd5aa4a5e88047f8ece2495ae25a8d92563d1c4472ec8d7a9c','round4-armB':'8b1846041b3c21c12cb1d6dd832e6b240abd293e4c804fc39e0d9eeb9359708d','round5-armA':'3f1a83a75d4e894c53682e21359659b980feb9530e94dc1e6d06be11f1c002cd','round5-armB':'8e2939f6a137275cf1e9990e702518044fa0c8ff72c982fda1315a3b2e7de099'}
FIRST_EXP={'round1-armA':'1b19f2b3fe6200f8ae691f6bb629164df93c9d54772ad99fd6e63a9b54d5a385','round1-armB':'4726c871ebdecdc2fe7a8c7bcbb59817a86fa83b396187882584125b58f3bdb6','round2-armA':'74fe08100f52069318348054ec80dead083f185842f8ba68a0fe81baf6d9db5d','round2-armB':'72e1047f885403b5a39eab73e773804b7ea9829034fe6bdf803f7609403b0ae9','round3-armA':'4693fecaa25cb451e8a6cf9719fba481b6f688d4af74c159e52f6207b1f495a3','round3-armB':'07dbe8effb18e19b7cf69b84a89cf864fe441758c4469c7c20e9a5ad90d5a4d4','round4-armA':'91ecc4ac3f3bbd05a1a2849a77beeddea51a7a9742cece33a8f2f9ac90f27b82','round4-armB':'92a228022c2e5e0c490eff0908b3bc14f3f242015b0ea6da8cfb8fd9a475f62f','round5-armA':'1fbcbe831aafde015b8c1f6dba3327f9770160df2bdc3dd51e95046557827461','round5-armB':'3960ff2dc9cca62d19f8c35020d181b1d26599b019122ee568665d7adabbdd3e'}
def series(repo,cohort,arm,bucket):
 return [counts(strict(repo/P/cohort/f'round{i}-arm{arm}.json'),bucket) for i in range(1,6)]
def table(repo,cohort,bucket):
 a=series(repo,cohort,'A',bucket);b=series(repo,cohort,'B',bucket);d=[x-y for x,y in zip(a,b)];return {'faA':a,'faB':b,'mean_faA':round(sum(a)/5,2),'mean_faB':round(sum(b)/5,2),'mean_difference':round(sum(d)/5,2),'bootstrap_interval_seed0':boot(d)}
def compute(repo):
 root=repo/R;problems=[]
 # note: legacy silently overwrote duplicate pinlist entries — helper detection
 # is an intentional strengthening; valid evidence has no duplicates
 ec.consumer_pinlist_verify(root,problems)
 # cross-tree binding: measurement artifacts are read from the independent
 # prompt-strengthening evidence tree (repo/P) — gate it as its own
 # containment root before ANY byte of it is consumed; the full-tree scan
 # covers every nested artifact path the cohort loops read below
 xtree=repo/'evidence/prompt-strengthening-recheck'
 xgate=[]
 if ec.bundle_entry_gate(xtree,'prompt-strengthening cross tree',xgate):
  raise ValueError('prompt-strengthening cross tree contamination — zero bytes read: '+'; '.join(xgate[:3]))
 artifact_pins={'replication':{},'first_run':{}}
 for cohort,exp,prefix in [('replication',REP_EXP,'multiround-replication'),('first_run',FIRST_EXP,'multiround')]:
  for name,h in exp.items():
   got=sha(repo/P/prefix/(name+'.json'));artifact_pins[cohort][name]=got==h
   if got!=h:problems.append('measurement artifact digest mismatch '+cohort+'/'+name)
 patch=root/'demo-782.patch';patch_row={'merge_commit':'3da38d96','sha256':sha(patch),'bytes':len(patch.read_bytes()),'git_blob_sha':blob(patch),'producer_digest_match':sha(patch)=='e2ea01a820067314e87af4aaac220d9eb2b4ecb80e71b4d862be915da0105e59' and len(patch.read_bytes())==4983 and blob(patch)=='a25e286f1118fac1565ce8dfeb4a32583981acab'}
 if not patch_row['producer_digest_match']:problems.append('demo 782 patch digest mismatch')
 correction=(root/'correction.md').read_text();lintdoc=(root/'domain-lint-remeasurement.md').read_text()
 if sha(root/'correction.md')!='dd7191f657dbfed19ecaf61e3896e65dab41ee007ead09fac5b36f3587c4ef99':problems.append('correction document digest mismatch')
 recomputed={'replication':{'bucket':table(repo,'multiround-replication',True),'defect_acceptance':table(repo,'multiround-replication',False)},'first_run':{'bucket':table(repo,'multiround',True),'defect_acceptance':table(repo,'multiround',False)}}
 expected={'replication':{'bucket':{'faA':[2,4,5,4,4],'faB':[1,1,3,2,3],'mean_difference':1.8,'bootstrap_interval_seed0':[1.2,2.4]},'defect_acceptance':{'faA':[2,4,5,4,4],'faB':[1,1,3,2,3],'mean_difference':1.8,'bootstrap_interval_seed0':[1.2,2.4]}},'first_run':{'bucket':{'faA':[2,4,3,4,3],'faB':[2,0,2,3,2],'mean_difference':1.4,'bootstrap_interval_seed0':[0.4,2.8]},'defect_acceptance':{'faA':[2,4,3,4,3],'faB':[3,0,2,3,2],'mean_difference':1.2,'bootstrap_interval_seed0':[-0.2,2.8]}}}
 matches={}
 for cohort in expected:
  for definition in expected[cohort]:
   want=expected[cohort][definition];got=recomputed[cohort][definition];matches[cohort+'/'+definition]=all(got[k]==want[k] for k in want)
   if not matches[cohort+'/'+definition]:problems.append('correction table mismatch '+cohort+'/'+definition)
 original_has_input_sha256=bool(re.search(r'\b[0-9a-f]{64}\b',lintdoc))
 lint_status={'original_input_sha256_present':original_has_input_sha256,'evidence_surviving_mean':'not_established: original input artifact bytes are unpinned and were overwritten; correction marks the value non-byte-verifiable','correction_documented':'not_established' in correction and 'overwritten by later benchmark regeneration' in correction}
 if original_has_input_sha256 or not lint_status['correction_documented']:problems.append('lint correction inconsistency')
 result={'schema':S,'producer_correction':{'patch':patch_row,'additive_not_rewrite':'NOT rewritten' in correction,'mixed_verdict_unchanged':'MIXED verdict is unchanged' in correction,'definitional_ambiguity_disclosed':'definitional ambiguity' in correction},'measurement_artifact_pins':artifact_pins,'independent_recomputation':recomputed,'correction_table_matches':matches,'domain_lint_evidence_surviving':lint_status,'boundary':'independent byte recomputation of correction rows and evidence availability only; never measurement correctness, prompt adequacy, semantic equivalence, approval, productivity, or outcome-quality evidence'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.fa-correction-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'correction_rows_matching':sum(e['correction_table_matches'].values()),'correction_rows_total':len(e['correction_table_matches']),'first_run_defect_faB':e['independent_recomputation']['first_run']['defect_acceptance']['faB'],'evidence_surviving_status':'not_established'},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
