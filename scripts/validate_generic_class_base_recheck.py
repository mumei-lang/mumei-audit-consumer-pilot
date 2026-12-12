#!/usr/bin/env python3
import argparse
import collections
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
S='mumei-audit-consumer-pilot.generic-class-base-recheck/v0';R=Path('evidence/generic-class-base-recheck')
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
 raw=(root/'generic-class-base-remeasurement.tar.gz').read_bytes();files={}
 with tarfile.open(root/'generic-class-base-remeasurement.tar.gz','r:gz') as t:
  for m in t:
   # tar member names are untrusted carriers: traversal/absolute/non-normalized
   # members never key evidence even in-memory — the archive is digest-pinned
   # but member paths are consumed as lookup keys and must bind exactly
   if ec.strict_relpath(m.name) is None:
    problems.append('tar member path is not a confined POSIX relative normalized path: '+repr(m.name))
    continue
   if m.isfile():files[m.name]=t.extractfile(m).read()
 man=strict_bytes(files['remeasure15/artifact-hashes.json']);mism=[];count=0
 for lane,repos in man.items():
  for target,rows in repos.items():
   for suffix,e in rows.items():
    count+=1;b=files.get(f'remeasure15/{lane}/{target}/{suffix}')
    if b is None or sha(b)!=e['sha256'] or len(b)!=e['bytes']:mism.append(f'{lane}/{target}/{suffix}')
 targets=['packaging','requests','click','urllib3','dateutil'];rows={}
 for target in targets:
  b=json.loads(files[f'remeasure15/before/{target}/audit.json']);a=json.loads(files[f'remeasure15/after/{target}/audit.json']);bf=[z['fingerprint'] for z in b['findings']];af=[z['fingerprint'] for z in a['findings']];bs=set(bf);aset=set(af);bc=collections.Counter(bf);ac=collections.Counter(af);removed=bs-aset
  shared_multiplicity_reductions={f:{'before_rows':bc[f],'after_rows':ac[f],'row_reduction':bc[f]-ac[f]} for f in sorted(bs&aset) if bc[f]>ac[f]}
  rows[target]={'before_rows':len(bf),'after_rows':len(af),'before_distinct_fingerprints':len(bs),'after_distinct_fingerprints':len(aset),'removed_fingerprints':len(removed),'added_fingerprints':len(aset-bs),'removed_rows_total':sum(max(bc[f]-ac[f],0) for f in bc),'fully_removed_fingerprint_row_contribution':sum(bc[f] for f in removed),'shared_fingerprint_row_reduction':sum(x['row_reduction'] for x in shared_multiplicity_reductions.values()),'shared_multiplicity_reductions':shared_multiplicity_reductions,'verification_status_transitions':sum(statusmap(b).get(k)!=statusmap(a).get(k) for k in set(statusmap(b))|set(statusmap(a))),'before_sha256':sha(files[f'remeasure15/before/{target}/audit.json']),'after_sha256':sha(files[f'remeasure15/after/{target}/audit.json']),'extraction_full':sorted({r.get('extraction_status') for r in b.get('file_results',[])}|{r.get('extraction_status') for r in a.get('file_results',[])})==['full'],'spec_extraction_gap_delta':specgapcount(b)-specgapcount(a)}
 expected_rows={'packaging':(190,190),'requests':(134,134),'click':(176,159),'urllib3':(167,167),'dateutil':(332,332)}
 expected_removed={'packaging':0,'requests':0,'click':15,'urllib3':0,'dateutil':0}
 table_ok=all((rows[t]['before_rows'],rows[t]['after_rows'])==expected_rows[t] and rows[t]['removed_fingerprints']==expected_removed[t] and rows[t]['added_fingerprints']==0 and rows[t]['verification_status_transitions']==0 and rows[t]['extraction_full'] for t in targets) and rows['click']['removed_rows_total']==17 and rows['click']['fully_removed_fingerprint_row_contribution']==15 and rows['click']['shared_fingerprint_row_reduction']==2 and len(rows['click']['shared_multiplicity_reductions'])==2
 inv={'internal_entries':count,'internal_mismatches':mism,'archive_sha256_match':sha(raw)=='d66f2446a2843e4b37cab2618e5cf5881a3a3cc766d98f13ac3359962ba38eae','archive_bytes_match':len(raw)==705539,'internal_manifest_sha256_match':sha(files['remeasure15/artifact-hashes.json'])=='a53ea96139b7ad2e7158e54fd8af4f911d71d49ff58b18d655c954c40e0226aa','internal_manifest_bytes_match':len(files['remeasure15/artifact-hashes.json'])==7175,'table_match':table_ok}
 if mism or not inv['archive_sha256_match'] or not inv['archive_bytes_match'] or not inv['internal_manifest_sha256_match'] or not inv['internal_manifest_bytes_match'] or not table_ok:problems.append('generic-class-base evidence mismatch')
 patch=(root/'agent-1696.patch').read_bytes();impl=(root/'agent-1695.patch').read_bytes();result={'schema':S,'producer_patches':{'implementation_1695':{'merge_commit':'4c25e28605180f6244f3f0c840e7ae30fb5f1175','sha256':sha(impl),'bytes':len(impl)},'evidence_1696':{'merge_commit':'a0fc7cae4cad752a64e35c25f1201a5b3577b915','sha256':sha(patch),'bytes':len(patch)}},'inventory':inv,'rows':rows,'boundary':'independent byte and row-presence recomputation only; never correctness, adequacy, precision, recall, false-alarm-zero, defect absence, implementation correctness, approval, productivity, or outcome-quality evidence'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.generic-class-base-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':e['inventory'],'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
