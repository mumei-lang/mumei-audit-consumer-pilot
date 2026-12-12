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
S='mumei-audit-consumer-pilot.noise-byte-recompute/v0';R=Path('evidence/noise-byte-recompute')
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
def readtar(p,problems):
 out={}
 with tarfile.open(p,'r:gz') as t:
  for m in ec.safe_tar_members(t,problems):
   if m.isfile():out[m.name]=t.extractfile(m).read()
 return out
def statusmap(x):
 return {r.get("source_file"):r.get("verification_status") for r in x.get("file_results",[]) if isinstance(r,dict)}
def compute(repo):
 root=repo/R;problems=[]
 ec.consumer_pinlist_verify(root,problems)
 outer=strict(root/'manifest.json');archives={};integrity={}
 for fn,x in outer['archives'].items():
  # outer manifest archive keys are producer-controlled dynamic paths:
  # strict lexical + pre-read closure before any archive byte is read
  arp=ec.pin_read_problems(root,fn) if isinstance(fn,str) else ['archive key is not a string']
  if arp:
   problems.extend('archive path closure: '+m for m in arp)
   continue
  raw=(root/fn).read_bytes();files=readtar(root/fn,problems);archives[fn]=files
  integrity[fn]={'archive_sha256_match':sha(raw)==x['sha256'],'archive_bytes_match':len(raw)==x['bytes'],'internal_manifest_sha256_match':False,'internal_entries':0,'internal_mismatches':[]}
  mb=files[x['source_directory']+'/artifact-hashes.json'];integrity[fn]['internal_manifest_sha256_match']=sha(mb)==x['internal_manifest_sha256'] and len(mb)==x['internal_manifest_bytes']
  man=strict_bytes(mb);count=0
  for lane,repos in man.items():
   for target,rows in repos.items():
    for suffix,e in rows.items():
     count+=1
     if fn.startswith('adoption'):name=f"{x['source_directory']}/{lane}/{target}.{suffix}"
     else:name=f"{x['source_directory']}/{lane}/{target}/{suffix}"
     b=files.get(name)
     if b is None or sha(b)!=e['sha256'] or len(b)!=e['bytes']:integrity[fn]['internal_mismatches'].append(name)
  integrity[fn]['internal_entries']=count
  if not integrity[fn]['archive_sha256_match'] or not integrity[fn]['archive_bytes_match'] or not integrity[fn]['internal_manifest_sha256_match'] or integrity[fn]['internal_mismatches']:problems.append('archive integrity mismatch '+fn)
 targets=['packaging','requests','click','urllib3','dateutil']
 post={}
 f=archives['post-noise-batch-remeasurement.tar.gz']
 for target in targets:
  bb=f[f'remeasure8/before/{target}/audit.json'];ab=f[f'remeasure8/after/{target}/audit.json'];b=json.loads(bb);a=json.loads(ab)
  post[target]={'before_rows':len(b['findings']),'after_rows':len(a['findings']),'byte_identical':bb==ab,'before_sha256':sha(bb),'after_sha256':sha(ab),'fingerprint_delta':len({z['fingerprint'] for z in b['findings']}^{z['fingerprint'] for z in a['findings']}),'extraction_statuses':sorted({r.get('extraction_status') for r in b.get('file_results',[])}),'verification_status_transitions':sum(statusmap(b).get(k)!=statusmap(a).get(k) for k in set(statusmap(b))|set(statusmap(a)))}
 expected_post={'packaging':772,'requests':381,'click':734,'urllib3':415,'dateutil':337}
 post_ok=all(post[t]['before_rows']==expected_post[t] and post[t]['after_rows']==expected_post[t] and post[t]['byte_identical'] and post[t]['fingerprint_delta']==0 and post[t]['extraction_statuses']==['full'] and post[t]['verification_status_transitions']==0 for t in targets)
 if not post_ok:problems.append('post-noise zero transition mismatch')
 typ={}
 f=archives['type-context-remeasurement.tar.gz']
 for target in targets:
  b=json.loads(f[f'remeasure9/before/{target}/audit.json']);a=json.loads(f[f'remeasure9/after/{target}/audit.json']);bs={z['fingerprint'] for z in b['findings']};aset={z['fingerprint'] for z in a['findings']}
  typ[target]={'before_rows':len(b['findings']),'after_rows':len(a['findings']),'removed_fingerprints':len(bs-aset),'added_fingerprints':len(aset-bs),'verification_status_transitions':sum(statusmap(b).get(k)!=statusmap(a).get(k) for k in set(statusmap(b))|set(statusmap(a))),'extraction_statuses_before':sorted({r.get('extraction_status') for r in b.get('file_results',[])}),'extraction_statuses_after':sorted({r.get('extraction_status') for r in a.get('file_results',[])})}
 expected_type={'packaging':(772,220,441),'requests':(381,134,198),'click':(734,196,443),'urllib3':(415,211,170),'dateutil':(337,337,0)}
 type_ok=all((typ[t]['before_rows'],typ[t]['after_rows'],typ[t]['removed_fingerprints'])==expected_type[t] and typ[t]['added_fingerprints']==0 and typ[t]['verification_status_transitions']==0 and typ[t]['extraction_statuses_before']==['full'] and typ[t]['extraction_statuses_after']==['full'] for t in targets)
 if not type_ok:problems.append('type-context row reduction mismatch')
 adopt={};f=archives['adoption-noise-reduction-remeasurement.tar.gz']
 for target in targets:
  row={}
  for lane in ['before','after']:
   b=f[f'adoption-remeasure-controlled/{lane}/{target}.json'];x=json.loads(b);row[lane]={'rows':len(x['findings']),'category_counts':dict(sorted(collections.Counter(z['category'] for z in x['findings']).items())),'exit':int(f[f'adoption-remeasure-controlled/{lane}/{target}.exit'].strip()),'fingerprints':sorted(z['fingerprint'] for z in x['findings']),'verification_status':x.get('verification_status')}
  adopt[target]=row
 expected_adopt={'packaging':(7,6),'requests':(2,2),'click':(9,9),'urllib3':(4,5),'dateutil':(7,7)}
 adopt_ok=all((adopt[t]['before']['rows'],adopt[t]['after']['rows'])==expected_adopt[t] and adopt[t]['before']['exit']==0 and adopt[t]['after']['exit']==0 for t in targets)
 key_rows={'packaging_lookup_environment_before': '3a009c7786e053675882cc095859ecf74b6e9f4b206d563970da10e4ae716fae' in adopt['packaging']['before']['fingerprints'],'packaging_lookup_environment_coverage_after':'ec879b6c827de8106da1364e87219023cc86ad7a7f6670d94a9576efa083699f' in adopt['packaging']['after']['fingerprints'],'packaging_parse_wheel_before':'102afd6e8527d37166cccdc9e80e9eb3073495cbd72edab5bf662c617138bf0d' in adopt['packaging']['before']['fingerprints'],'packaging_parse_wheel_after_absent':'102afd6e8527d37166cccdc9e80e9eb3073495cbd72edab5bf662c617138bf0d' not in adopt['packaging']['after']['fingerprints'],'dateutil_name_from_string_same':'8ecc056d230e62bfcd05d79268a02bac0b178c40f1b0d3d49251648500fb2889' in adopt['dateutil']['before']['fingerprints'] and '8ecc056d230e62bfcd05d79268a02bac0b178c40f1b0d3d49251648500fb2889' in adopt['dateutil']['after']['fingerprints'],'urllib3_type_checking_coverage_after':'01a18c8312b1d1fed7351400931b69dd3b728eaac9b989a6a74efd8efc2d15da' in adopt['urllib3']['after']['fingerprints']}
 if not adopt_ok or not all(key_rows.values()):problems.append('adoption noise batch mismatch')
 patches={'agent-1683':{'merge_commit':'b8f5fbd3c3adffb89e9c0baa1132251e0dff099e','sha256':sha((root/'agent-1683.patch').read_bytes()),'bytes':len((root/'agent-1683.patch').read_bytes())},'agent-1684':{'merge_commit':'d2dedf7901fda84b416241375f0f53faadb8c20c','sha256':sha((root/'agent-1684.patch').read_bytes()),'bytes':len((root/'agent-1684.patch').read_bytes())}}
 result={'schema':S,'producer_patches':patches,'archive_integrity':integrity,'post_noise_zero_transition':{'rows':post,'verified_zero_transition':post_ok},'type_context_row_reduction':{'rows':typ,'verified_table':type_ok},'adoption_noise_batch':{'rows':adopt,'verified_machine_table':adopt_ok,'key_row_checks':key_rows},'provider_fail_closed_1684':'not_established: implementation patch bytes are pinned, but no raw behavioral test output is vendored for independent verification','boundary':'independent byte and row recomputation only; never correctness, adequacy, precision, recall, false-alarm-zero, defect absence, implementation correctness, approval, productivity, or outcome-quality evidence'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.noise-byte-recompute-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'post_zero_transition':e['post_noise_zero_transition']['verified_zero_transition'],'type_table':e['type_context_row_reduction']['verified_table'],'adoption_table':e['adoption_noise_batch']['verified_machine_table'],'key_rows':sum(e['adoption_noise_batch']['key_row_checks'].values())},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
