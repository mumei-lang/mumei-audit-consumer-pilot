#!/usr/bin/env python3
"""Independent consumer re-check of mumei-agent#1678 human lane wiring evidence."""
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
S='mumei-audit-consumer-pilot.human-lane-wiring-recheck/v0';R=Path('evidence/human-lane-wiring-recheck');COMMIT='88b124fd769f4aa5a078437dcd8e6ed7c95b389d'
def js(p):
 def h(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=h)
def git_blob_sha(p):
 b=p.read_bytes();return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def scan(root):
 problems=[];base=root/R
 if ec.bundle_entry_gate(base,'bundle',problems):return {'schema':S},problems
 plp=ec.pinlist_read_closure(base)
 if plp:return {'schema':S},plp
 pin=js(base/'PINNED_SOURCE.json');pin_paths=[x['path'] for x in pin.get('files',[])]
 if len(pin_paths)!=len(set(pin_paths)):problems.append('duplicate pinned source path')
 exp={x['path']:x for x in pin.get('files',[])};act={str(x.relative_to(base)):x for x in base.rglob('*') if x.is_file() and x.name!='PINNED_SOURCE.json'}
 for x in sorted(set(exp)^set(act)):problems.append('pin coverage mismatch '+x)
 for x in sorted(set(exp)&set(act)):
  erp=ec.pin_read_problems(base,x)
  if erp:problems.extend(erp);continue
  b=act[x].read_bytes()
  if exp[x].get('sha256')!=hashlib.sha256(b).hexdigest() or exp[x].get('byte_count')!=len(b):problems.append('pin digest mismatch '+x)
 if pin.get('producer_repo')!='mumei-lang/mumei-agent' or pin.get('producer_commit')!=COMMIT:problems.append('producer pin mismatch')
 patch=(base/'producer/mumei-agent-1678.patch').read_bytes();patch_meta={'sha256':hashlib.sha256(patch).hexdigest(),'byte_count':len(patch),'git_blob_sha':hashlib.sha1(b'blob '+str(len(patch)).encode()+b'\0'+patch).hexdigest(),'producer_report_match':hashlib.sha256(patch).hexdigest()=='2a68e1bc2d5c7bf24a13f23d5060be438056fcf455d16cd04bc5747829081444' and len(patch)==3382 and hashlib.sha1(b'blob '+str(len(patch)).encode()+b'\0'+patch).hexdigest()=='c51cc195b0d0eab1b20c2d911a5fbb1c15a3b320'}
 text=patch.decode();changed=sorted(set(re.findall(r'^diff --git a/(.*?) b/',text,re.MULTILINE)))
 scope={'changed_files':changed,'exact_test_and_doc_only':changed==['docs/analysis/2026-12-06-human-lane-separation-wiring.md','tests/test_report_formatter.py'],'json_sarif_gate_files_changed':[x for x in changed if x.endswith(('.json','.sarif')) or 'gate' in x or 'schema' in x]}
 test=(base/'producer/test_report_formatter.py').read_text();doc=(base/'producer/2026-12-06-human-lane-separation-wiring.md').read_text();probe=js(base/'direct-probe.json')
 wiring={'test_name_present':'test_default_human_audit_output_contains_lane_counts_from_finalized_result' in test,'production_finalize_path':'_finalize_audit_result(result)' in test,'production_human_format_path':'_format_result(result, "human")' in test,'verified_count_assertion':'verified_line.endswith("`1`")' in test,'hypothesis_count_assertion':'hypothesis_line.endswith("`0`")' in test,'fingerprint_assertion':'result.findings[0]["fingerprint"][:12] in report' in test,'doc_acknowledges_old_pin':'3aae5c059e071ebd' in doc and 'predates' in doc,'doc_output_surface_boundary':'No JSON schema, SARIF projection, tier metadata, fingerprint, fail-on policy,\nor gate behavior changes' in doc,'test_git_blob_match':git_blob_sha(base/'producer/test_report_formatter.py')=='2d606b0f3f02bbb1be12aff01eeb025b6a5f2514','doc_git_blob_match':git_blob_sha(base/'producer/2026-12-06-human-lane-separation-wiring.md')=='4065bc3f5bc0a84011120e3de22c1bc2f8b6b2a7'}
 direct_probe={'exit_code':probe.get('exit_code'),'one_passed':'1 passed' in probe.get('stdout',''),'no_failures':'failed' not in probe.get('stdout',''),'exact_commit_pin':probe.get('producer_commit')==COMMIT,'command_exact':probe.get('command')=='PYTHONPATH=<producer-checkout> <test-venv-python> -m pytest -q tests/test_report_formatter.py::test_default_human_audit_output_contains_lane_counts_from_finalized_result','environmental_boundary':'environmental dependency' in probe.get('boundary','')}
 if not patch_meta['producer_report_match'] or not scope['exact_test_and_doc_only'] or scope['json_sarif_gate_files_changed'] or not all(wiring.values()) or direct_probe['exit_code']!=0 or not direct_probe['one_passed'] or not direct_probe['no_failures'] or not direct_probe['exact_commit_pin'] or not direct_probe['command_exact'] or not direct_probe['environmental_boundary']:problems.append('human lane wiring evidence mismatch')
 assessment={'stale_gap_resolution':'the #318 byte-identical captures are confirmed as pre-#1672-pin evidence; #1678 adds current-production wiring regression coverage rather than changing behavior','independent_probe':'consumer executed the exact pinned regression test at merge commit and recorded exit 0 / 1 passed; this is an environmental direct probe, not a byte-reproducible CI artifact','boundary':'production wiring evidence only; no correctness, adequacy, false-alarm-zero, semantic-equivalence, approval, or outcome-quality claim'}
 return {'schema':S,'surface':'mumei-agent human audit lane wiring','patch':patch_meta,'change_scope':scope,'wiring_evidence':wiring,'direct_probe':direct_probe,'producer_claim_assessment':assessment},problems
def validate(repo,artifact):
 try:d=js(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:e,p=scan(repo)
 except Exception as x:return {'outcome':'not_established','problems':['scan failed '+type(x).__name__]}
 if json.dumps(d,sort_keys=True,separators=(',',':'))!=json.dumps(e,sort_keys=True,separators=(',',':')):p.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.human-lane-wiring-recheck-validation/v0','outcome':'verified' if not p else 'not_established','problems':p,'summary':{'changed_files':e['change_scope']['changed_files'],'direct_probe_exit_code':e['direct_probe']['exit_code'],'one_passed':e['direct_probe']['one_passed']},'boundary':e['producer_claim_assessment']['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();r=validate(a.repo,a.artifact);print(json.dumps(r,sort_keys=True));return 1 if r['problems'] else 0
if __name__=='__main__':raise SystemExit(main())
