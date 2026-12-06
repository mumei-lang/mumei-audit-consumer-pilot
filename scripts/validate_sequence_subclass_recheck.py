#!/usr/bin/env python3
import argparse,hashlib,json,tarfile
from pathlib import Path
S='mumei-audit-consumer-pilot.sequence-subclass-recheck/v0';R=Path('evidence/sequence-subclass-recheck')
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
 root=repo/R;problems=[];pin={}
 for line in (root/'CONSUMER_PINLIST.sha256').read_text().splitlines():
  h,b,rel=line.split(maxsplit=2)
  if rel in pin:problems.append('duplicate consumer pinlist entry '+rel)
  pin[rel]=(h,int(b))
 actual={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p.name not in {'CONSUMER_PINLIST.sha256','.gitattributes'}}
 if set(pin)!=actual:problems.append('consumer pinlist file set mismatch')
 for rel,(h,b) in pin.items():
  q=root/rel
  if not q.is_file() or sha(q.read_bytes())!=h or len(q.read_bytes())!=b:problems.append('consumer pinlist mismatch '+rel)
 raw=(root/'sequence-subclass-remeasurement.tar.gz').read_bytes();files={}
 with tarfile.open(root/'sequence-subclass-remeasurement.tar.gz','r:gz') as t:
  for m in t:
   if m.isfile():files[m.name]=t.extractfile(m).read()
 man=strict_bytes(files['remeasure14/artifact-hashes.json']);mism=[];count=0
 for lane,repos in man.items():
  for target,rows in repos.items():
   for suffix,e in rows.items():
    count+=1;b=files.get(f'remeasure14/{lane}/{target}/{suffix}')
    if b is None or sha(b)!=e['sha256'] or len(b)!=e['bytes']:mism.append(f'{lane}/{target}/{suffix}')
 targets=['packaging','requests','click','urllib3','dateutil'];rows={}
 for target in targets:
  b=json.loads(files[f'remeasure14/before/{target}/audit.json']);a=json.loads(files[f'remeasure14/after/{target}/audit.json']);bs={z['fingerprint'] for z in b['findings']};aset={z['fingerprint'] for z in a['findings']}
  rows[target]={'before_rows':len(b['findings']),'after_rows':len(a['findings']),'removed_fingerprints':len(bs-aset),'added_fingerprints':len(aset-bs),'verification_status_transitions':sum(statusmap(b).get(k)!=statusmap(a).get(k) for k in set(statusmap(b))|set(statusmap(a))),'before_sha256':sha(files[f'remeasure14/before/{target}/audit.json']),'after_sha256':sha(files[f'remeasure14/after/{target}/audit.json']),'extraction_full':sorted({r.get('extraction_status') for r in b.get('file_results',[])}|{r.get('extraction_status') for r in a.get('file_results',[])})==['full'],'spec_extraction_gap_delta':specgapcount(b)-specgapcount(a)}
 expected_rows={'packaging':(190,190),'requests':(134,134),'click':(176,176),'urllib3':(167,167),'dateutil':(337,332)}
 expected_removed={'packaging':0,'requests':0,'click':0,'urllib3':0,'dateutil':5}
 table_ok=all((rows[t]['before_rows'],rows[t]['after_rows'])==expected_rows[t] and rows[t]['removed_fingerprints']==expected_removed[t] and rows[t]['added_fingerprints']==0 and rows[t]['verification_status_transitions']==0 and rows[t]['extraction_full'] for t in targets)
 inv={'internal_entries':count,'internal_mismatches':mism,'archive_sha256_match':sha(raw)=='4bfd93936cecdd38ef00d63aa88370dbc4bff644f0ba91306b303abd139c21ac','archive_bytes_match':len(raw)==706726,'internal_manifest_sha256_match':sha(files['remeasure14/artifact-hashes.json'])=='b35a445419034ddce13ae7bedd92fa424c86819703ba231ff975acf0ce81e32b','internal_manifest_bytes_match':len(files['remeasure14/artifact-hashes.json'])==7175,'table_match':table_ok}
 if mism or not inv['archive_sha256_match'] or not inv['archive_bytes_match'] or not inv['internal_manifest_sha256_match'] or not inv['internal_manifest_bytes_match'] or not table_ok:problems.append('sequence-subclass evidence mismatch')
 patch=(root/'agent-1694.patch').read_bytes();result={'schema':S,'producer_patch':{'merge_commit':'a61335f4368f06a0c66ff71966b09d4be94b9d48','sha256':sha(patch),'bytes':len(patch)},'inventory':inv,'rows':rows,'boundary':'independent byte and row-presence recomputation only; never correctness, adequacy, precision, recall, false-alarm-zero, defect absence, implementation correctness, approval, productivity, or outcome-quality evidence'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.sequence-subclass-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':e['inventory'],'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
