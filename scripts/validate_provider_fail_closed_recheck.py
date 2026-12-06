#!/usr/bin/env python3
import argparse,hashlib,json,re
from pathlib import Path
S='mumei-audit-consumer-pilot.provider-fail-closed-recheck/v0';R=Path('evidence/provider-fail-closed-recheck')
def strict_bytes(b):
 def hook(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(b.decode(),object_pairs_hook=hook)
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
 man=strict(root/'artifact-hashes.json');entries={};mism=[]
 for rel,e in sorted(man.items()):
  p=root/rel;b=p.read_bytes() if p.is_file() else None;ok=b is not None and sha(b)==e['sha256'] and len(b)==e['bytes'];entries[rel]=ok
  if not ok:mism.append(rel)
 if set(man)!={'command.txt','exit-code.txt','pytest-stderr.txt','pytest-stdout.txt','source-commit.txt'}:problems.append('artifact hash entry set mismatch')
 if mism:problems.append('artifact hash mismatch')
 cmd=(root/'command.txt').read_text();out=(root/'pytest-stdout.txt').read_text();err=(root/'pytest-stderr.txt').read_bytes();exitcode=(root/'exit-code.txt').read_text().strip();src=(root/'source-commit.txt').read_text().strip()
 expected=['tests/test_code_to_spec.py::test_extract_from_file_provider_403_fails_closed','tests/test_code_to_spec.py::test_extract_from_file_provider_error_statuses_fail_closed','tests/test_code_to_spec.py::test_extract_from_file_without_llm_key_keeps_deterministic_mode','tests/test_code_to_spec.py::test_split_extraction_provider_error_does_not_become_partial_success','tests/test_audit.py::test_audit_pipeline_provider_error_is_fail_closed','tests/test_audit.py::test_audit_exit_code_provider_error_is_operational_failure','tests/test_audit.py::test_audit_pipeline_provider_429_keeps_rate_limit_classification']
 passed=re.findall(r'^PASSED (\S+)$',out,re.M)
 behavior={'exit_zero':exitcode=='0','stderr_empty':err==b'','source_commit_exact':src=='d2dedf7901fda84b416241375f0f53faadb8c20c','command_has_exactly_seven_tests':sorted(x for x in expected if x in cmd)==sorted(expected) and len(re.findall(r'tests/test_[^\s]+::[^\s]+',cmd))==7,'passed_exact_command_set':sorted(passed)==sorted(expected),'summary_seven_passed':re.search(r'^7 passed in ',out,re.M) is not None,'stdout_prefix_seven_dots':out.startswith('.......'),'manifest_sha256_match':sha((root/'artifact-hashes.json').read_bytes())=='c375094e6ea48db7f3cf3af3762c6b6b43cdfc785e2069b34e65877f952c8101','manifest_bytes_match':len((root/'artifact-hashes.json').read_bytes())==633}
 if not all(behavior.values()) or mism:problems.append('provider fail-closed behavioral capture mismatch')
 patch=(root/'agent-1686.patch').read_bytes();result={'schema':S,'producer_patch':{'merge_commit':'9967f2677a17694aa3a7ac24b9b8b960244f968d','sha256':sha(patch),'bytes':len(patch)},'artifact_entries':entries,'behavior':behavior,'passed_tests':passed,'boundary':'independent byte and recorded-test-output consistency only; one passing regression run is never correctness, adequacy, recall, coverage, defect absence, implementation correctness, approval, productivity, or outcome-quality evidence'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.provider-fail-closed-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'behavior_verified':all(e['behavior'].values()),'passed_tests':len(e['passed_tests']),'artifact_entries':sum(e['artifact_entries'].values())},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
