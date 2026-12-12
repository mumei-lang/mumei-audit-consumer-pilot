#!/usr/bin/env python3
import argparse
import hashlib
import json
from pathlib import Path

try:
 import evidence_containment as ec
except ImportError:
 import sys as _sysc
 _sysc.path.insert(0,str(Path(__file__).resolve().parent))
 import evidence_containment as ec
S='mumei-audit-consumer-pilot.readiness-evidence-recheck/v0';R=Path('evidence/readiness-evidence-recheck')
def strict(p):
 def hook(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=hook)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(p):
 b=p.read_bytes();return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def exact(a,b):
 if type(a) is not type(b):return False
 if isinstance(a,dict):return a.keys()==b.keys() and all(exact(a[k],b[k]) for k in a)
 if isinstance(a,list):return len(a)==len(b) and all(exact(x,y) for x,y in zip(a,b))
 return a==b
def compute(repo):
 root=repo/R;problems=[]
 # note: legacy silently overwrote duplicate pinlist entries — helper detection
 # is an intentional strengthening; valid evidence has no duplicates
 ec.consumer_pinlist_verify(root,problems)
 idx=strict(root/'patch-index.json');patches={}
 for repo,rows in idx.items():
  for pr,x in rows.items():
   # patch_file is a producer-controlled dynamic path carrier: strict lexical
   # + pre-read closure before any byte read — absolute/traversal/backslash/
   # symlink/nonregular carriers are never opened, even when the index itself
   # is coherently re-pinned
   pf=x['patch_file'] if isinstance(x,dict) else None
   rp=ec.pin_read_problems(root,pf) if isinstance(pf,str) else ['patch_file path is not a string']
   if rp:
    problems.extend(rp);ok=False;p=None
   else:
    p=root/pf;ok=p.is_file() and sha(p)==x['sha256'] and len(p.read_bytes())==x['bytes'] and blob(p)==x['git_blob_sha']
   patches[f'{repo}#{pr}']={'merge_commit':x['merge_commit'],'sha256':x['sha256'],'bytes':x['bytes'],'git_blob_sha':x['git_blob_sha'],'match':ok}
   if not ok:problems.append('patch digest mismatch '+repo+'#'+pr)
 docs={str(p.relative_to(root/'producer-docs')):sha(p) for p in (root/'producer-docs').rglob('*.md')}
 array=(root/'producer-docs/mumei/2026-12-06-machine-tv-array-memory-go-no-go.md').read_text();real=(root/'producer-docs/mumei/2026-12-06-machine-tv-real-byte-decode-replay.md').read_text();lean=(root/'producer-docs/mumei-lean/2026-12-06-phase4-structural-lemma-real-unknowns.md').read_text()
 docpin={'1644':'c172f1299f2398f8449857f56d5cbbddb20b0f0f3e6824166137e68828e3e62e','1653':'0ae0c56f49361ee16bc391317ab3986db596ed60cb759ffab4c27a86f6c26994','1655':'4a74e724745643ca8f9b063a5d81eb74829926d05223354ad9837d0f5af6798b','1688':'fdab8ef3d1f085b3aa924b78c63f065fe015536c29422a2c1ea8a3c70216b3b9','1689':'44cce814b77df6eef12cbb9139bc912236f3e7b813abb46356116a2f92dfb9cf'}
 docpin_match={}
 for pr,h in docpin.items():
  x=patches['mumei#'+pr]
  row=f"| #{pr} | `{x['merge_commit']}` | `{h}` | {x['bytes']} | `{x['git_blob_sha']}` |"
  docpin_match[pr]=x['sha256']==h and row in array
  if not docpin_match[pr]:problems.append('array memory patch pin row mismatch '+pr)
 replay_hash='338a1a8579538dcec2a2ca31eed5f17dd8f51ff8dc76b3b4868d89b61c2121f7'
 replay_hash_present=replay_hash in real
 surface={'machine_tv_docs':sum(k.startswith('mumei/') for k in docs),'lean_docs':sum(k.startswith('mumei-lean/') for k in docs),'array_memory_documented_patch_pins_match':docpin_match,'real_byte_replay_reports_test_output_hash':replay_hash_present,'lean_report_counts_present':all(x in lean for x in ['59 modules / 356 atoms','350 verified','3 unknown','0/356'])}
 availability={'machine_tv_patch_evidence':'verified: merged patch bytes are digest-pinned and vendored','machine_tv_symbolic_or_decode_outcomes':'not_established: raw test logs/objdump logs/replay output bytes are not durably vendored; consumer cannot independently re-execute or reimplement producer semantics as byte proof','machine_tv_admission_decision':'not_established as measurement truth; documentation consistently frames no-go as design/evidence assessment, not proof of correctness','lean_patch_evidence':'verified: merged patch bytes are digest-pinned and vendored','lean_std_unknown_scan':'not_established: per-module certificates, raw scan output, solver logs, and escalation bundle bytes are not vendored; table counts cannot be independently recomputed','lean_axiom_audit_behavior':'not_established: implementation patch bytes are pinned, but no raw live Lean audit output bytes are vendored for independent behavioral verification'}
 result={'schema':S,'patch_pins':{'total':len(patches),'matching':sum(x['match'] for x in patches.values()),'entries':patches},'producer_docs':{'count':len(docs),'sha256':docs},'documented_surface':surface,'independent_recheck':availability,'required_producer_evidence':['for Machine-TV replay/semantic claims, publish raw cargo test logs, objdump/llvm-objdump logs, llvm-mc logs, fixture object/section bytes, and exact command environment manifest as durable digest-pinned bytes','for Lean std scan, publish all proof certificates, escalation bundle, verify-cert output, scan summary rows, and solver/stdout/stderr logs as durable digest-pinned bytes','for live Lean axiom-audit claims, publish axiom_audit.json/log and lake build output bytes or mark the behavioral claim non-byte-reproducible'],'boundary':'independent patch/doc byte pinning and evidence availability classification only; never implementation correctness, proof correctness, semantic equivalence, admission adequacy, approval, productivity, or outcome-quality evidence'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.readiness-evidence-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'patch_pins':[e['patch_pins']['matching'],e['patch_pins']['total']],'producer_docs':e['producer_docs']['count'],'not_established_rechecks':sum(v.startswith('not_established') for v in e['independent_recheck'].values())},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
