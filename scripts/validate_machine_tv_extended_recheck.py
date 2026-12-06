#!/usr/bin/env python3
import argparse,gzip,hashlib,json,tarfile
from pathlib import Path
S='mumei-audit-consumer-pilot.machine-tv-extended-recheck/v0';R=Path('evidence/machine-tv-extended-recheck');P='2026-12-06'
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
 raw=(root/'machine-tv-2026-12-06.tar.gz').read_bytes();files={}
 with tarfile.open(root/'machine-tv-2026-12-06.tar.gz','r:gz') as t:
  for m in t:
   if m.isfile() and m.name.startswith(P+'/'):files[m.name[len(P)+1:]]=t.extractfile(m).read()
 man=strict_bytes(files['manifest.json']);rows=[];bad=[]
 for a in man['artifacts']:
  stored=files.get(a['file']);data=stored
  if stored is not None and a['encoding']=='gzip':
   try:data=gzip.decompress(stored)
   except Exception:data=None
  row={'artifact':a['artifact'],'status':a['status'],'encoding':a['encoding'],'sha256_match':data is not None and sha(data)==a['sha256'],'bytes_match':data is not None and len(data)==a['bytes'],'reported_pin_match':a.get('reported_sha256') is None or a['reported_sha256']==a['sha256'],'stored_sha256_match':a.get('stored_sha256') is None or (stored is not None and sha(stored)==a['stored_sha256']),'stored_bytes_match':a.get('stored_bytes') is None or (stored is not None and len(stored)==a['stored_bytes']),'source_prs':a['source_prs']}
  rows.append(row)
  if not all(row[k] for k in ['sha256_match','bytes_match','reported_pin_match','stored_sha256_match','stored_bytes_match']):bad.append(a['artifact'])
 inv={'artifacts':len(rows),'original':sum(r['status']=='original' for r in rows),'regenerated':sum(r['status']=='regenerated' for r in rows),'digest_mismatches':bad,'manifest_sha256_match':sha(files['manifest.json'])=='cdf382d7325ac664a63fcaeb429760dff14347a9e807ae30ca632a267d92b999','original_exact':sum(r['status']=='original' for r in rows)==32,'regenerated_exactly_clippy_1688':[r['artifact'] for r in rows if r['status']=='regenerated']==['1688-clippy.log']}
 if bad or not inv['manifest_sha256_match'] or not inv['original_exact'] or not inv['regenerated_exactly_clippy_1688'] or len(rows)!=33:problems.append('machine-tv evidence digest inventory mismatch')
 replay=strict_bytes(files['1698-read-at-machine-tv.json']) if '1698-read-at-machine-tv.json' in files else {}
 patch=(root/'mumei-1703.patch').read_bytes();patch2=(root/'mumei-1704.patch').read_bytes()
 def rawfile(name):
  import gzip
  b=files[name]
  return gzip.decompress(b) if name.endswith('.gz') else b
 specific={'1701_llvm_objdump_digest':sha(rawfile('1701-llvm-objdump.log'))=='05a8522d13a937ef8d6b33fa123a384e12a7c8dfab0dca87378b630ae3ccff02','1701_llvm_objdump_callq_present':b'callq' in rawfile('1701-llvm-objdump.log'),'1701_machine_tv_286_passed':b'286 passed; 0 failed' in rawfile('1701-machine-tv.log.gz'),'1701_clippy_digest':sha(rawfile('1701-clippy.log'))=='281ee64a89e9ce92aac403f839a4888d6c19f5b85d04515d7780776be29b5814','1701_clippy_finished_absent_prefix_only':b'Finished' not in rawfile('1701-clippy.log'),'1702_machine_tv_283_passed':b'283 passed; 0 failed' in rawfile('1702-machine-tv.log.gz')}
 if not all(specific.values()):problems.append('machine-tv 1701/1702 specific log mismatch')
 result={'schema':S,'producer_patch':{'merge_commit':'9e865b4f6cf6c24153e3d90b29a3590986cfa42b','sha256':sha(patch),'bytes':len(patch)},'producer_patch_1704':{'merge_commit':'88238e90b10aa5db604a20c7e70ca9f38b6d337f','sha256':sha(patch2),'bytes':len(patch2)},'specific_log_checks':specific,'archive':{'sha256':sha(raw),'bytes':len(raw)},'inventory':inv,'rows':rows,'read_at_replay_keys':sorted(replay.keys()) if isinstance(replay,dict) else [],'not_established':['#1701 clippy log is explicitly prefix-only: because it lacks a Cargo Finished line, clippy completion is not established from these bytes','semantic correctness, translation correctness, ISA adequacy and implementation correctness remain outside this byte/aggregate validation'],'boundary':'independent byte and manifest recomputation only; regenerated evidence is never laundered into original capture; no correctness, adequacy, approval, productivity, or outcome-quality verdict'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.machine-tv-extended-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':e['inventory'],'not_established':e['not_established'],'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
