#!/usr/bin/env python3
import argparse
import hashlib
import json
import re
from pathlib import Path

try:
 import evidence_containment as ec
except ImportError:
 import sys as _sysc
 _sysc.path.insert(0,str(Path(__file__).resolve().parent))
 import evidence_containment as ec
S='mumei-audit-consumer-pilot.noise-remeasurement-recheck/v0';R=Path('evidence/noise-remeasurement-recheck')
DOCS=['2026-12-06-adoption-noise-reduction-remeasurement.md','2026-12-06-post-noise-batch-remeasurement.md','2026-12-06-type-context-remeasurement.md']
def strict(p):
 def hook(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=hook)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def compute(repo):
 root=repo/R;problems=[]
 # root binding: entries name producer-docs files and resolve under
 # root/'producer-docs', while the pinlist itself lives at the evidence root —
 # the whole tree is gated once, the pinlist gets pre-read closure, and
 # entries get strict lexical/duplicate validation through the helper with
 # verify=False because this validator records per-entry digest metadata in
 # its output instead of only problem-listing mismatches (byte-exact output
 # semantics). The tree is exactly closed: producer-docs contains only the
 # three pinned documents (fileset=True) and the evidence root contains only
 # the pinlist plus the producer-docs directory (shape assertion) — any
 # stray regular entry at either level is a fail-closed problem.
 entries=ec.consumer_pinlist_verify(root/'producer-docs',problems,gate_root=root,pinlist_path=root/'CONSUMER_PINLIST.sha256',fileset=True,verify=False,shape=({'CONSUMER_PINLIST.sha256'},{'producer-docs'}))
 pin={}
 for n,(h,b) in entries.items():
  xrp=ec.pin_read_problems(root/'producer-docs',n)
  if xrp:
   problems.extend(xrp);continue
  p=root/'producer-docs'/n;ok=p.is_file() and sha(p)==h and len(p.read_bytes())==b;pin[n]={'sha256':sha(p) if p.is_file() else None,'expected_sha256':h,'bytes':len(p.read_bytes()) if p.is_file() else 0,'expected_bytes':b,'match':ok}
  if not ok:problems.append('producer doc pin mismatch '+n)
 texts={n:(root/'producer-docs'/n).read_text() for n in DOCS}
 hexes=re.findall(r'`([0-9a-f]{64})`',texts['2026-12-06-post-noise-batch-remeasurement.md']+texts['2026-12-06-type-context-remeasurement.md'])
 local_refs=sorted(set(re.findall(r'/home/ubuntu/remeasure\d+/artifact-hashes\.json',''.join(texts.values()))))
 committed_audit=list((root/'producer-docs').glob('**/audit.json'))
 post=texts['2026-12-06-post-noise-batch-remeasurement.md'];typ=texts['2026-12-06-type-context-remeasurement.md']
 equal_pairs=len(re.findall(r'\| before \| [^|]+ \| `([0-9a-f]{64})` \| \d+ \|\n\| after \| [^|]+ \| `\1` \| \d+ \|',post))
 post_result=post.split('## Result',1)[1].split('The `audit.json` bytes',1)[0] if '## Result' in post and 'The `audit.json` bytes' in post else ''
 target_re=r'^\| (packaging|requests|click|urllib3|dateutil) \|'
 row_tables={'post_noise_targets':len(re.findall(target_re,post_result,re.MULTILINE)),'type_context_targets':len(re.findall(target_re,typ,re.MULTILINE))}
 result={'schema':S,'producer_docs':pin,'artifact_availability':{'committed_audit_json_files':len(committed_audit),'local_manifest_references':local_refs,'raw_audit_bytes_independent_consumer_access':'not_established','reason':'reports pin hashes but do not vendor or otherwise commit the raw audit.json/artifact-hashes bytes; absolute local paths are not durable consumer evidence'},'documented_evidence_surface':{'post_noise_hash_entries':len(re.findall(r'`[0-9a-f]{64}`',post)),'type_context_hash_entries':len(re.findall(r'`[0-9a-f]{64}`',typ)),'post_noise_before_after_equal_digest_pairs':equal_pairs,'target_rows':row_tables,'pinned_revisions_present':all(x in ''.join(texts.values()) for x in ['19a13d0652ab358ac6be3f069a7fb2f1b304ac73','6e83187b8feb273ed4c6cdab5efd8d54901dfab3','cf19179e8e2fd54c601378cec9e0d21bb12b6fb1'])},'independent_recheck':{'post_noise_zero_transition':'not_established: raw bytes unavailable; identical producer-declared hashes are consistent but not independently recomputed','type_context_row_reduction':'not_established: raw before/after bytes unavailable; row/fingerprint counts cannot be recomputed','adoption_noise_batch':'not_established: report lacks raw audit artifact digest pins and bytes'},'required_producer_evidence':['commit or otherwise durably publish byte-addressed audit.json/audit.sarif/meta.json/stdout/stderr artifacts for each lane-target pair','publish artifact-hashes.json bytes rather than only local-path digest references','for adoption noise batch, add raw artifact digest pins or mark the measurement non-byte-reproducible'],'boundary':'independent evidence availability and report-internal consistency inventory only; never correctness, noise-reduction adequacy, precision, recall, false-alarm-zero, approval, productivity, or outcome-quality evidence'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 def exact(a,b):
  if type(a) is not type(b):return False
  if isinstance(a,dict):return a.keys()==b.keys() and all(exact(a[k],b[k]) for k in a)
  if isinstance(a,list):return len(a)==len(b) and all(exact(x,y) for x,y in zip(a,b))
  return a==b
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.noise-remeasurement-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'producer_docs':len(e['producer_docs']),'raw_bytes_available':e['artifact_availability']['raw_audit_bytes_independent_consumer_access']!='not_established','not_established_rechecks':sum(v.startswith('not_established') for v in e['independent_recheck'].values())},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
