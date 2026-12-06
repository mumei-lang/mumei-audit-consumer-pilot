#!/usr/bin/env python3
import argparse,hashlib,json
from pathlib import Path
S='mumei-audit-consumer-pilot.lane-c-round4-prereg-recheck/v0';R=Path('evidence/lane-c-round4-prereg-recheck')
def strict(p):
 def h(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=h)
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
 doc=(root/'2026-12-06-lane-c-round4-preregistration.md').read_bytes();patch=(root/'demo-783.patch').read_bytes();t=' '.join(doc.decode(errors='replace').split())
 checks={'patch_digest':sha(patch)=='9832a3db5df8724c9882d17ac754d1ad44d19da5218df3d8f59e252df5264bd0','patch_bytes':len(patch)==9056,'doc_digest':sha(doc)=='cec38294de516c70dace2ddddc371e8a5df97eed9e0820a8e9c79f6957344e53','doc_bytes':len(doc)==8563,'evidence_dir_preregistered':'docs/analysis/evidence/lane-c-round4-2026-12-06' in t,'pins_exact':'`f971acce` (develop, merge of #1679)' in t and '`fb5b4652` (develop, `mumei 0.7.3`)' in t,'temperature_zero_exact':'`temperature: 0`' in t and '--llm-temperature 0' in t,'llm_call_gate_exact':'`llm_usage.calls` missing or 0' in t,'preflight_not_attempt':'returns HTTP 200' in t and 'This preflight is not an attempt' in t,'provider_void_explicit':'401/402/403' in t and 'provider-wide failure' in t and 'no LLM calls recorded' in t,'round2_symmetric_round3_excluded':'round 4 vs round 2, symmetric' in t and 'Round 3 is void and is not a comparison partner' in t,'confounds_disclosed':all(x in t for x in ['#1671','temperature alone','run-to-run model variance']),'no_historical_rewrite':'round-2 records and the void round-3 record are not modified' in t,'no_measurement_claim':'Before execution' in t or 'pre-registration' in t}
 if not all(checks.values()):problems.append('lane-c round4 preregistration recomputation mismatch')
 result={'schema':S,'producer_patch':{'merge_commit':'abeeccb0c46b46d44e8569accb87493b3f6b926d','sha256':sha(patch),'bytes':len(patch)},'checks':checks,'inventory':{'checks':len(checks)},'boundary':'independent byte/pin/preregistration-text recomputation only; registration existence is never measurement execution, LLM behavior, implementation correctness, lane reliability, coverage adequacy, approval, productivity, or outcome-quality evidence'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.lane-c-round4-prereg-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'checks':sum(e['checks'].values())},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
