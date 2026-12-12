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
S='mumei-audit-consumer-pilot.lean-unknown-taxonomy-recheck/v0';R=Path('evidence/lean-unknown-taxonomy-recheck');SCAN=Path('evidence/lean-phase4-scan-recheck/phase4-std-scan.tar.gz')
def strict(p):
 def h(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=h)
def sha(b):return hashlib.sha256(b).hexdigest()
def exact(a,b):return type(a) is type(b) and (a==b if not isinstance(a,dict) else a.keys()==b.keys() and all(exact(a[k],b[k]) for k in a))
def compute(repo):
 root=repo/R;problems=[]
 ec.consumer_pinlist_verify(root,problems)
 # cross-tree binding: the scan archive is read from the independent
 # lean-phase4-scan evidence tree — gate it as its own containment root
 # before any byte of it is consumed
 xtree=repo/SCAN.parent
 xgate=[]
 if ec.bundle_entry_gate(xtree,'lean-phase4-scan cross tree',xgate):
  raise ValueError('lean-phase4-scan cross tree contamination — zero bytes read: '+'; '.join(xgate[:3]))
 doc=(root/'2026-12-06-std-unknown-3-atoms-taxonomy.md').read_bytes();text=doc.decode();patch=(root/'mumei-lean-181.patch').read_bytes()
 files={}
 with tarfile.open(repo/SCAN,'r:gz') as tf:
  for m in ec.safe_tar_members(tf.getmembers(),problems):
   if m.isfile():files[m.name]=tf.extractfile(m).read()
 cert=files.get('2026-12-06-phase4-std-scan/raw/std/algebra/finite_field.proof-cert.json',b'');bundle=files.get('2026-12-06-phase4-std-scan/raw/std/algebra/finite_field.escalation-bundle.json',b'')
 checks={'doc_digest':sha(doc)=='0c1ac1117e121635d09c506a273ed571e9b00c134a40a1e0fb36800476f5f47f','doc_bytes':len(doc)==10537,'patch_digest':sha(patch)=='e18c14b2cae5ef395677b49dff2e4a36bdc6790c9c16a2063b192eaf5f7c5fae','patch_bytes':len(patch)==11010,'cert_input_digest':sha(cert)=='1a3b5f22c2e349646736686fe7a0df46987b79bebf15b735cc1a3de50939dd14','bundle_input_digest':sha(bundle)=='39c6dda786dfe9ce396b30d69304256c84007fefea124dcdab78f49cfeca7430','unknown_atoms_named':all(x in text for x in ['ff_zero_eq_zero','ff_mul_add_distributive','ff_pow_square_expands']),'vm_local_replay_disclosed':'VM-local under' in text,'no_implementation_decision':'Do not open an implementation PR' in text,'generated_lean_pin_documented':'c899706e95d9eaf33ac471f0e4338dc0da311f134957a0d56369a1d0b23be769' in text}
 if not all(checks.values()):problems.append('lean unknown taxonomy consistency mismatch')
 result={'schema':S,'producer_patch':{'merge_commit':'8fc06db656e2b0c3f4f8963ec7ab321153dfe179','sha256':sha(patch),'bytes':len(patch)},'checks':checks,'live_replay_claims':{'status':'producer_declared_not_byte_established','reason':'replay outputs are documented as VM-local and are not vendored as byte-addressable evidence'},'established':'taxonomy document bytes, producer patch bytes, and pinned #180 input byte identity','boundary':'independent byte/document consistency only; never proof correctness, translation semantics, adequacy, lane applicability truth, approval, or outcome quality'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.lean-unknown-taxonomy-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'checks':sum(e['checks'].values()),'live_replay_claims':e['live_replay_claims']['status']},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
