#!/usr/bin/env python3
import argparse,gzip,hashlib,json,tarfile
from pathlib import Path
S='mumei-audit-consumer-pilot.write-trace-recheck/v0';R=Path('evidence/write-trace-recheck')
def strict_bytes(b):
 def h(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(b.decode(),object_pairs_hook=h)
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
 archive=(root/'write-trace-evidence.tar.gz').read_bytes();p1706=(root/'mumei-1706.patch').read_bytes();p1707=(root/'mumei-1707.patch').read_bytes();oracle=(root/'2026-12-06-machine-tv-store-write-trace-oracle.md').read_bytes();decision=(root/'2026-12-06-machine-tv-store-lift-decision-inputs.md').read_bytes()
 files={};names=[]
 with tarfile.open(root/'write-trace-evidence.tar.gz','r:gz') as t:
  for m in t:
   if m.isfile():names.append(m.name);files[m.name]=t.extractfile(m).read()
 base='2026-12-06-write-trace/';man=strict_bytes(files[base+'manifest.json']);replay=strict_bytes(files[base+'store-write-trace-replay.json']);clippy=files[base+'clippy.log'];gz=files[base+'machine-tv.log.gz'];log=gzip.decompress(gz);text=log.decode(errors='replace')
 entries=man['artifacts'];by={x['artifact']:x for x in entries};rawok={}
 for x in entries:
  b=files.get(base+x['file'],b'');actual=gzip.decompress(b) if x.get('encoding')=='gzip' else b
  rawok[x['artifact']]=sha(actual)==x['sha256'] and len(actual)==x['bytes'] and (x.get('encoding')!='gzip' or (sha(b)==x['stored_sha256'] and len(b)==x['stored_bytes']))
 extracted=[]
 for line in text.splitlines():
  if line.startswith('store_trace_replay '):extracted.append(json.loads(line.split(' ',1)[1]))
 extracted=sorted(extracted,key=lambda x:x['case']);cases=replay['cases'];dist={v:sum(c['trace_verdict']==v for c in cases) for v in ['Ok(())','Err(TraceMismatch)','Err(OutsideBuffer)','Err(ProtectedFrame)','Err(Wrap)']};transient=next((c for c in cases if c['case']=='transient_restore'),{})
 checks={'patch1706_digest':sha(p1706)=='554eec71d32a2a56c4eb2255ba831017d8b9deb02f1f1321b98f83846600f0c5','patch1706_bytes':len(p1706)==46292,'patch1707_digest':sha(p1707)=='98f560471cb73994ce8a3cb621c008839cf2428585a7136d4cd1507abf62deef','patch1707_bytes':len(p1707)==2830,'oracle_doc_digest':sha(oracle)=='b44e606e163d87fd91265262227bed6476fb720f6967ffe9bd17b4d5e31ba3e7','decision_doc_digest':sha(decision)=='7183bdc4b74fd37dee7a1f7a19c325723ca127e211fcdc85e8deb51cdeb02209','archive_exact_file_set':set(files)=={base+x for x in ['.gitattributes','MANIFEST.md','clippy.log','machine-tv.log.gz','manifest.json','store-write-trace-replay.json']},'archive_no_duplicate_names':len(names)==len(set(names)),'gitattributes_binary':files.get(base+'.gitattributes')==b'* -text\n','manifest_digest':sha(files[base+'manifest.json'])=='67d33414d67bef560b62d6fbded136438cbc3245e62f928d0f3f09d9db950ce0','manifest_source_commit':man.get('source_commit')=='f964c1b483a22a7700e19ec847a628954a6ebf40' and all(x.get('source_commit')==man.get('source_commit') for x in entries),'artifact_count_3':len(entries)==3,'artifact_raw_pins_match':all(rawok.values()),'machine_log_test_summary':'292 passed; 0 failed' in text and 'Exit code: 0' in text,'clippy_completion':'Finished `dev` profile' in clippy.decode(errors='replace') and 'Exit code: 0' in clippy.decode(errors='replace'),'replay_digest':sha(files[base+'store-write-trace-replay.json'])=='39ca249ba891bcdd704601fd8709ecd6066816f4218d5bd21df8a7eda07355a4','replay_bytes':len(files[base+'store-write-trace-replay.json'])==6513,'replay_cases_14':len(cases)==14,'replay_matches_log_records':exact(cases,extracted),'verdict_distribution_exact':dist=={'Ok(())':4,'Err(TraceMismatch)':5,'Err(OutsideBuffer)':3,'Err(ProtectedFrame)':1,'Err(Wrap)':1},'transient_restore_rejected':transient.get('trace_verdict')=='Err(OutsideBuffer)' and transient.get('outside_unchanged') is True}
 if not all(checks.values()):problems.append('write-trace evidence recomputation mismatch')
 result={'schema':S,'producer_patches':{'1706':{'merge_commit':'00dc647d9d512ddb03769d174e032dbbdea42172','sha256':sha(p1706),'bytes':len(p1706)},'1707':{'merge_commit':'36968929eb506da039715e7031e84aac6d9ea13f','sha256':sha(p1707),'bytes':len(p1707)}},'checks':checks,'inventory':{'file_count':len(files),'artifact_count':len(entries),'extracted_records':len(extracted),'verdict_distribution':dist,'transient_restore':{'trace_verdict':transient.get('trace_verdict'),'outside_unchanged':transient.get('outside_unchanged')}},'boundary':'independent byte and replay-record recomputation only; test-only trace oracle evidence is never production store tracing, writable-object/FFI guarantee, all-path effect proof, implementation correctness, admission sufficiency, or outcome-quality evidence'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.write-trace-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'checks':sum(e['checks'].values()),'file_count':e['inventory']['file_count'],'replay_cases':len(e['inventory']['verdict_distribution'])},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
