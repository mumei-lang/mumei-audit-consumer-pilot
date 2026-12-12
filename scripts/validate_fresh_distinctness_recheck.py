#!/usr/bin/env python3
import argparse
import hashlib
import json
import tarfile
from pathlib import Path

try:
 import evidence_containment as ec
except ImportError:
 import sys as _sysc
 _sysc.path.insert(0,str(Path(__file__).resolve().parent))
 import evidence_containment as ec
S='mumei-audit-consumer-pilot.fresh-distinctness-recheck/v0';R=Path('evidence/fresh-distinctness-recheck')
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
def statusmap(x):return {r.get('source_file'):r.get('verification_status') for r in x.get('file_results',[]) if isinstance(r,dict)}
def specgapcount(x):return sum(len(r.get('spec_extraction_gaps') or []) for r in x.get('file_results',[]) if isinstance(r,dict))
def compute(repo):
 root=repo/R;problems=[]
 ec.consumer_pinlist_verify(root,problems,exempt={'.gitattributes'})
 raw=(root/'fresh-distinctness-remeasurement.tar.gz').read_bytes();files={}
 with tarfile.open(root/'fresh-distinctness-remeasurement.tar.gz','r:gz') as t:
  for m in t:
   # tar member names are untrusted carriers: traversal/absolute/non-normalized
   # members never key evidence even in-memory — the archive is digest-pinned
   # but member paths are consumed as lookup keys and must bind exactly
   if ec.strict_relpath(m.name) is None:
    problems.append('tar member path is not a confined POSIX relative normalized path: '+repr(m.name))
    continue
   if m.isfile():files[m.name]=t.extractfile(m).read()
 man=strict_bytes(files['remeasure13/artifact-hashes.json']);mism=[];count=0
 for lane,repos in man.items():
  for target,rows in repos.items():
   for suffix,e in rows.items():
    count+=1;b=files.get(f'remeasure13/{lane}/{target}/{suffix}')
    if b is None or sha(b)!=e['sha256'] or len(b)!=e['bytes']:mism.append(f'{lane}/{target}/{suffix}')
 targets=['packaging','requests','click','urllib3','dateutil'];rows={}
 for target in targets:
  b=json.loads(files[f'remeasure13/before/{target}/audit.json']);a=json.loads(files[f'remeasure13/after/{target}/audit.json']);bs={z['fingerprint'] for z in b['findings']};aset={z['fingerprint'] for z in a['findings']}
  rows[target]={'before_rows':len(b['findings']),'after_rows':len(a['findings']),'removed_fingerprints':len(bs-aset),'added_fingerprints':len(aset-bs),'verification_status_transitions':sum(statusmap(b).get(k)!=statusmap(a).get(k) for k in set(statusmap(b))|set(statusmap(a))),'before_sha256':sha(files[f'remeasure13/before/{target}/audit.json']),'after_sha256':sha(files[f'remeasure13/after/{target}/audit.json']),'extraction_full':sorted({r.get('extraction_status') for r in b.get('file_results',[])}|{r.get('extraction_status') for r in a.get('file_results',[])})==['full'],'spec_extraction_gap_delta':specgapcount(b)-specgapcount(a)}
 table_ok=all(rows[t]['before_rows']==rows[t]['after_rows'] and rows[t]['removed_fingerprints']==0 and rows[t]['added_fingerprints']==0 and rows[t]['verification_status_transitions']==0 and rows[t]['extraction_full'] and rows[t]['spec_extraction_gap_delta']==0 and rows[t]['before_sha256']==rows[t]['after_sha256'] for t in targets)
 inv={'internal_entries':count,'internal_mismatches':mism,'archive_sha256_match':sha(raw)=='724ee9be364a997000000a82d15a49bb54dca09852612cf78b90212c93637940','archive_bytes_match':len(raw)==706744,'internal_manifest_sha256_match':sha(files['remeasure13/artifact-hashes.json'])=='ce3f8d991a3006595a0f42f0c7e60fcb26b555a53288026be097ee01cae2261b','internal_manifest_bytes_match':len(files['remeasure13/artifact-hashes.json'])==7176,'table_match':table_ok}
 if mism or not inv['archive_sha256_match'] or not inv['archive_bytes_match'] or not inv['internal_manifest_sha256_match'] or not inv['internal_manifest_bytes_match'] or not table_ok:problems.append('fresh-distinctness evidence mismatch')
 patch=(root/'agent-1692.patch').read_bytes();result={'schema':S,'producer_patch':{'merge_commit':'c0469ce69d195b95a0b3258844a1a32c12e36441','sha256':sha(patch),'bytes':len(patch)},'inventory':inv,'rows':rows,'boundary':'independent byte and row-presence recomputation only; never correctness, adequacy, precision, recall, false-alarm-zero, defect absence, implementation correctness, approval, productivity, or outcome-quality evidence'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.fresh-distinctness-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':e['inventory'],'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
