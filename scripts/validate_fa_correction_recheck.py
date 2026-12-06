#!/usr/bin/env python3
import argparse,hashlib,json,random
from pathlib import Path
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
def series(repo,cohort,arm,bucket):
 return [counts(strict(repo/P/cohort/f'round{i}-arm{arm}.json'),bucket) for i in range(1,6)]
def table(repo,cohort,bucket):
 a=series(repo,cohort,'A',bucket);b=series(repo,cohort,'B',bucket);d=[x-y for x,y in zip(a,b)];return {'faA':a,'faB':b,'mean_faA':round(sum(a)/5,2),'mean_faB':round(sum(b)/5,2),'mean_difference':round(sum(d)/5,2),'bootstrap_interval_seed0':boot(d)}
def compute(repo):
 root=repo/R;problems=[];pinlist={}
 for line in (root/'CONSUMER_PINLIST.sha256').read_text().splitlines():
  h,b,rel=line.split(maxsplit=2);pinlist[rel]=(h,int(b))
 actual={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p.name!='CONSUMER_PINLIST.sha256'}
 if set(pinlist)!=actual:problems.append('consumer pinlist file set mismatch')
 for rel,(h,b) in pinlist.items():
  p=root/rel
  if not p.is_file() or sha(p)!=h or len(p.read_bytes())!=b:problems.append('consumer pinlist mismatch '+rel)
 patch=root/'demo-782.patch';patch_row={'merge_commit':'3da38d96','sha256':sha(patch),'bytes':len(patch.read_bytes()),'git_blob_sha':blob(patch),'producer_digest_match':sha(patch)=='e2ea01a820067314e87af4aaac220d9eb2b4ecb80e71b4d862be915da0105e59' and len(patch.read_bytes())==4983 and blob(patch)=='a25e286f1118fac1565ce8dfeb4a32583981acab'}
 if not patch_row['producer_digest_match']:problems.append('demo 782 patch digest mismatch')
 correction=(root/'correction.md').read_text();lintdoc=(root/'domain-lint-remeasurement.md').read_text()
 recomputed={'replication':{'bucket':table(repo,'multiround-replication',True),'defect_acceptance':table(repo,'multiround-replication',False)},'first_run':{'bucket':table(repo,'multiround',True),'defect_acceptance':table(repo,'multiround',False)}}
 expected={'replication':{'bucket':{'faA':[2,4,5,4,4],'faB':[1,1,3,2,3],'mean_difference':1.8,'bootstrap_interval_seed0':[1.2,2.4]},'defect_acceptance':{'faA':[2,4,5,4,4],'faB':[1,1,3,2,3],'mean_difference':1.8,'bootstrap_interval_seed0':[1.2,2.4]}},'first_run':{'bucket':{'faA':[2,4,3,4,3],'faB':[2,0,2,3,2],'mean_difference':1.4,'bootstrap_interval_seed0':[0.4,2.8]},'defect_acceptance':{'faA':[2,4,3,4,3],'faB':[3,0,2,3,2],'mean_difference':1.2,'bootstrap_interval_seed0':[-0.2,2.8]}}}
 matches={}
 for cohort in expected:
  for definition in expected[cohort]:
   want=expected[cohort][definition];got=recomputed[cohort][definition];matches[cohort+'/'+definition]=all(got[k]==want[k] for k in want)
   if not matches[cohort+'/'+definition]:problems.append('correction table mismatch '+cohort+'/'+definition)
 original_has_input_sha256='1321682b1d80bda23b58b4efefe302c9af5425289716ac093700d5008de67e3d' in lintdoc
 lint_status={'original_input_sha256_present':original_has_input_sha256,'evidence_surviving_mean':'not_established: original input artifact bytes are unpinned and were overwritten; correction marks the value non-byte-verifiable','correction_documented':'not_established' in correction and 'overwritten by later benchmark regeneration' in correction}
 if original_has_input_sha256 or not lint_status['correction_documented']:problems.append('lint correction inconsistency')
 result={'schema':S,'producer_correction':{'patch':patch_row,'additive_not_rewrite':'NOT rewritten' in correction,'mixed_verdict_unchanged':'MIXED verdict is unchanged' in correction,'definitional_ambiguity_disclosed':'definitional ambiguity' in correction},'independent_recomputation':recomputed,'correction_table_matches':matches,'domain_lint_evidence_surviving':lint_status,'boundary':'independent byte recomputation of correction rows and evidence availability only; never measurement correctness, prompt adequacy, semantic equivalence, approval, productivity, or outcome-quality evidence'}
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
