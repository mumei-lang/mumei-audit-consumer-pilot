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
S='mumei-audit-consumer-pilot.go-loop-deferred-close-recheck/v0';R=Path('evidence/go-loop-deferred-close-recheck')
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
 raw=(root/'go-loop-deferred-close-remeasurement.tar.gz').read_bytes();files={}
 with tarfile.open(root/'go-loop-deferred-close-remeasurement.tar.gz','r:gz') as t:
  for m in t:
   # tar member names are untrusted carriers: traversal/absolute/non-normalized
   # members never key evidence even in-memory — the archive is digest-pinned
   # but member paths are consumed as lookup keys and must bind exactly
   if ec.strict_relpath(m.name) is None:
    problems.append('tar member path is not a confined POSIX relative normalized path: '+repr(m.name))
    continue
   if m.isfile():files[m.name]=t.extractfile(m).read()
 man=strict_bytes(files['remeasure21/artifact-hashes.json']);mism=[];count=0
 entries=man.get('artifacts') if isinstance(man,dict) else None
 if not isinstance(entries,list):mism.append('manifest artifacts malformed')
 else:
  for e in entries:
   count+=1;rel=e.get('path') if isinstance(e,dict) else None;b=files.get(f'remeasure21/{rel}')
   if b is None or sha(b)!=e.get('sha256') or len(b)!=e.get('bytes'):mism.append(str(rel))
 targets=['packaging','requests','click','urllib3','dateutil'];rows={}
 for target in targets:
  b=json.loads(files[f'remeasure21/before/{target}/audit.json']);a=json.loads(files[f'remeasure21/after/{target}/audit.json']);bs={z['fingerprint'] for z in b['findings']};aset={z['fingerprint'] for z in a['findings']}
  added_details=[]
  for z in a['findings']:
   if z['fingerprint'] in aset-bs:added_details.append({'fingerprint':z['fingerprint'],'category':z.get('category'),'severity':z.get('severity'),'triage_bucket':z.get('triage_bucket'),'evidence_tier':z.get('evidence_tier'),'message_has_html_text_injection_sink':'html_text_injection_sink' in z.get('message','')})
  rows[target]={'before_rows':len(b['findings']),'after_rows':len(a['findings']),'before_distinct_fingerprints':len(bs),'after_distinct_fingerprints':len(aset),'removed_fingerprints':len(bs-aset),'added_fingerprints':len(aset-bs),'added_fingerprint_details':added_details,'verification_status_transitions':sum(statusmap(b).get(k)!=statusmap(a).get(k) for k in set(statusmap(b))|set(statusmap(a))),'before_sha256':sha(files[f'remeasure21/before/{target}/audit.json']),'after_sha256':sha(files[f'remeasure21/after/{target}/audit.json']),'audit_bytes_equal':sha(files[f'remeasure21/before/{target}/audit.json'])==sha(files[f'remeasure21/after/{target}/audit.json']),'extraction_full':sorted({r.get('extraction_status') for r in b.get('file_results',[])}|{r.get('extraction_status') for r in a.get('file_results',[])})==['full'],'spec_extraction_gap_delta':specgapcount(b)-specgapcount(a)}
 expected_rows={'packaging':(191,191),'requests':(134,134),'click':(159,159),'urllib3':(168,168),'dateutil':(332,332)}
 expected_added={t:[] for t in targets}
 def detail_ok(t):
  ds=rows[t]['added_fingerprint_details']
  return sorted(x['fingerprint'] for x in ds)==expected_added[t] and all((not ds) or (x['category']=='coverage' and x['severity']=='info' and x['triage_bucket']=='informational' and x['evidence_tier']=='unsupported_extraction' and x['message_has_html_text_injection_sink']) for x in ds)
 table_ok=all((rows[t]['before_rows'],rows[t]['after_rows'])==expected_rows[t] and rows[t]['removed_fingerprints']==0 and detail_ok(t) and rows[t]['verification_status_transitions']==0 and rows[t]['extraction_full'] and rows[t]['spec_extraction_gap_delta']==0 and rows[t]['audit_bytes_equal'] for t in targets)
 inv={'internal_entries':count,'internal_mismatches':mism,'archive_sha256_match':sha(raw)=='e6da515eca33a4f29c21b0b84bd65977add85d41c9eba62faee7a14080b4f4ef','archive_bytes_match':len(raw)==966168,'internal_manifest_sha256_match':sha(files['remeasure21/artifact-hashes.json'])=='13d87b968a2427ed373c5c8ae75879605b964d1a62249399c7151ff7dd033b12','internal_manifest_bytes_match':len(files['remeasure21/artifact-hashes.json'])==7973,'table_match':table_ok}
 if mism or not inv['archive_sha256_match'] or not inv['archive_bytes_match'] or not inv['internal_manifest_sha256_match'] or not inv['internal_manifest_bytes_match'] or not table_ok:problems.append('go-loop-deferred-close evidence mismatch')
 patch=(root/'agent-1712.patch').read_bytes();result={'schema':S,'producer_patch':{'merge_commit':'fd2bc6636c2cb73a4e08933d3704432793280133','sha256':sha(patch),'bytes':len(patch)},'inventory':inv,'rows':rows,'boundary':'independent byte and row-presence recomputation only; never correctness, adequacy, precision, recall, false-alarm-zero, defect absence, implementation correctness, approval, productivity, or outcome-quality evidence'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.go-loop-deferred-close-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':e['inventory'],'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
