#!/usr/bin/env python3
import argparse,hashlib,json,tarfile
from pathlib import Path
S='mumei-audit-consumer-pilot.lean-live-replay-recheck/v0';R=Path('evidence/lean-live-replay-recheck')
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
 raw=(root/'std-unknown-live-replay.tar.gz').read_bytes();patch=(root/'mumei-lean-182.patch').read_bytes();files={};member_names=[]
 with tarfile.open(root/'std-unknown-live-replay.tar.gz','r:gz') as t:
  for m in t:
   if m.isfile():member_names.append(m.name);files[m.name]=t.extractfile(m).read()
 base='2026-12-06-std-unknown-3-atoms-live-replay/';sums={};dup=[]
 for line in files[base+'SHA256SUMS'].decode().splitlines():
  h,rel=line.split(None,1)
  if rel in sums:dup.append(rel)
  sums[rel]=h
 mism=[];matched=0
 for rel,h in sorted(sums.items()):
  b=files.get(base+rel)
  if b is not None and sha(b)==h:matched+=1
  else:mism.append(rel)
 runs={};atoms=['ff_zero_eq_zero','ff_mul_add_distributive','ff_pow_square_expands']
 for run in ['cert_run','bundle_run']:
  rp=base+run+'/replay/'
  summ=strict_bytes(files[rp+'summary.json']);consumer=strict_bytes(files[rp+'consumer-audit.json']);audit=files[rp+'axiom_audit.json'];lean=files[rp+'Generated/Std/Algebra/Finite_field.lean'];cert=files[rp+'finite_field.lean-cert.json']
  by=summ['metrics']['by_atom'];cmap={x['name']:x for x in consumer['atoms']}
  runs[run]={'summary_counts':[summ['total_candidates'],summ['total_unknown'],summ['total_generated']],'lean_fallback':{k:summ['lean_fallback'][k] for k in ['attempted','proved','known_witness_used']},'atom_statuses':{a:by[a]['status'] for a in atoms},'partial_translation':summ['metrics']['partial_translation'],'manual_lemma_required':summ['metrics']['manual_lemma_required'],'stale_translator':summ['metrics']['stale_translator'],'consumer_overall_status':consumer['overall_status'],'consumer_cert_sha256_matches':consumer['cert_sha256']==sha(cert),'raw_audit_sha256_matches':consumer['raw_audit_sha256']==sha(audit),'axiom_audit_digest':sha(audit),'generated_lean_digest':sha(lean),'kernel_axioms':{a:cmap[a]['kernel_axioms'] for a in atoms},'all_atoms_passed':all(cmap[a]['raw_audit_status']=='passed' and cmap[a]['effective_audit_status']=='passed' and not cmap[a]['scoped_allowance_applied'] and not cmap[a]['extra_axioms'] and not cmap[a]['disallowed_axioms'] for a in atoms)}
 checks={'patch_digest':sha(patch)=='754e1bccfa433ea811585867b0b019f0e5d1d7c949af33b7701398cbdd21a0ad','patch_bytes':len(patch)==179694,'file_count_23':len(files)==23,'archive_member_count_23':len(member_names)==23,'archive_no_duplicate_names':len(member_names)==len(set(member_names)),'archive_exact_file_set':set(files)=={base+'.gitattributes',base+'README.md',base+'SHA256SUMS'}|{base+rel for rel in sums},'sha256sum_rows_20':len(sums)==20,'sha256sum_no_duplicates':not dup,'sha256sum_all_match':matched==20 and not mism,'sha256sum_digest':sha(files[base+'SHA256SUMS'])=='25b536e1c566f2494d35213165e14df780ced38273c419963d7a7dda636f6dbb','gitattributes_binary':files[base+'.gitattributes']==b'* -text\n','both_routes_3of3':all(runs[r]['summary_counts']==[3,3,3] and runs[r]['lean_fallback']=={'attempted':3,'proved':3,'known_witness_used':0} for r in runs),'all_atoms_lean_verified':all(runs[r]['atom_statuses']=={a:'lean_verified' for a in atoms} for r in runs),'no_translation_friction':all((runs[r]['partial_translation'],runs[r]['manual_lemma_required'],runs[r]['stale_translator'])==(0,0,0) for r in runs),'consumer_audits_pass':all(runs[r]['consumer_overall_status']=='pass' and runs[r]['all_atoms_passed'] for r in runs),'raw_audit_pins_match':all(runs[r]['raw_audit_sha256_matches'] and runs[r]['axiom_audit_digest']=='b5d5be9b480f2fff6bce381ffc1024340d14742554938342a89afecc922ae446' for r in runs),'generated_lean_pin_match':all(runs[r]['generated_lean_digest']=='c899706e95d9eaf33ac471f0e4338dc0da311f134957a0d56369a1d0b23be769' for r in runs),'cert_sha_pins_match':all(runs[r]['consumer_cert_sha256_matches'] for r in runs),'axiom_sets_exact':all(runs[r]['kernel_axioms']=={'ff_zero_eq_zero':[],'ff_mul_add_distributive':['propext'],'ff_pow_square_expands':['propext']} for r in runs)}
 if not all(checks.values()):problems.append('lean live replay recomputation mismatch')
 result={'schema':S,'producer_patch':{'merge_commit':'611a70c8f784919daed2c6b507cf5b300f2e315b','sha256':sha(patch),'bytes':len(patch)},'inventory':{'sha256sum_rows':len(sums),'matched_rows':matched,'mismatches':mism,'file_count':len(files)},'checks':checks,'runs':runs,'boundary':'independent byte and recorded-output recomputation only; Lean kernel/audit evidence for generated theorems is never source-semantic preservation, translator correctness, structural-lane applicability, adequacy, approval, or outcome quality'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.lean-live-replay-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'checks':sum(e['checks'].values()),'sha256sum_rows':e['inventory']['sha256sum_rows'],'file_count':e['inventory']['file_count']},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
