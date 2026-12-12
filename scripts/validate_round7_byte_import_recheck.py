#!/usr/bin/env python3
"""Independent consumer re-check of mumei-demo#771 round7 byte import closure."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

try:
 import evidence_containment as ec
except ImportError:
 import sys as _sysc
 _sysc.path.insert(0,str(Path(__file__).resolve().parent))
 import evidence_containment as ec
S='mumei-audit-consumer-pilot.round7-byte-import-recheck/v0';R=Path('evidence/round7-byte-import-recheck');B=Path('evidence/iteration2-real-bundles/round7')
def js(p):
 def h(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=h)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(p):
 b=p.read_bytes();return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def pin_problems(root):
 p=[];base=root/R
 if ec.bundle_entry_gate(base,'bundle',p):return p
 plp=ec.pinlist_read_closure(base)
 if plp:return plp
 pin=js(base/'PINNED_SOURCE.json');pin_paths=[x['path'] for x in pin.get('files',[])]
 if len(pin_paths)!=len(set(pin_paths)):p.append('duplicate pinned source path')
 exp={x['path']:x for x in pin.get('files',[])};act={str(x.relative_to(base)):x for x in base.rglob('*') if x.is_file() and x.name!='PINNED_SOURCE.json'}
 for x in sorted(set(exp)^set(act)):p.append('pin coverage mismatch '+x)
 for x in sorted(set(exp)&set(act)):
  erp=ec.pin_read_problems(base,x)
  if erp:p.extend(erp);continue
  b=act[x].read_bytes()
  if exp[x].get('sha256')!=hashlib.sha256(b).hexdigest() or exp[x].get('byte_count')!=len(b):p.append('pin digest mismatch '+x)
 if pin.get('producer_commit')!='1d00c8984297080b0b0bf63e65a2d6bb7bd64190':p.append('producer commit pin mismatch')
 return p
def scan(root):
 # hard-stop ordering: outer contamination means zero reads under the outer
 # root; nested round7 contamination means zero reads under nested roots —
 # and consumer_path entries point into the nested trees, so the nested
 # gates must run BEFORE the import-index byte comparison loop, not after
 outer_gate=[]
 if ec.bundle_entry_gate(root/R,'bundle',outer_gate):
  raise ValueError('bundle contamination — zero bytes read: '+'; '.join(outer_gate[:3]))
 nested_gate=[]
 for lane in ('naturalistic','protection'):
  ec.bundle_entry_gate(root/B/lane,'nested bundle',nested_gate)
 if nested_gate:
  raise ValueError('nested bundle contamination — zero bytes read: '+'; '.join(nested_gate[:3]))
 problems=pin_problems(root);base=root/R;idx=js(base/'producer-import-index.json');files=idx.get('files',[]);keys=[(x.get('lane'),x.get('path')) for x in files];duplicates=len(keys)-len(set(keys));imports={'entries':len(files),'duplicate_entries':duplicates,'by_lane':{},'consumer_byte_matches':0,'git_blob_matches':0,'missing':[],'mismatched':[]}
 for x in files:
  lane=x.get('lane');imports['by_lane'][lane]=imports['by_lane'].get(lane,0)+1;p=root/x.get('consumer_path','')
  crp=ec.pin_read_problems(root,x.get('consumer_path',''))
  if crp:imports['mismatched'].append(x.get('path'));continue
  if not p.is_file():imports['missing'].append(x.get('path'));continue
  b=p.read_bytes()
  if hashlib.sha256(b).hexdigest()!=x.get('sha256') or len(b)!=x.get('byte_count'):imports['mismatched'].append(x.get('path'));continue
  imports['consumer_byte_matches']+=1
  if hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==x.get('git_blob_sha'):imports['git_blob_matches']+=1
 if idx.get('producer_repo')!='mumei-lang/mumei-demo' or idx.get('producer_commit')!='1d00c8984297080b0b0bf63e65a2d6bb7bd64190' or len(files)!=650 or duplicates or imports['by_lane']!={'naturalistic':403,'protection':247} or imports['mismatched'] or imports['consumer_byte_matches']!=642 or imports['git_blob_matches']!=642 or len(imports['missing'])!=8:problems.append('producer import index independent byte comparison mismatch')
 chains={}
 for lane,rows_n,access_n,cand_n in [('naturalistic',60,243,58),('protection',29,119,29)]:
  cp=base/'producer-artifacts'/f'{lane}.chain.json';raw=root/B/lane
  nc=[]
  if ec.bundle_entry_gate(raw,'nested bundle',nc):
   raise ValueError('nested bundle contamination — never read: '+'; '.join(nc[:3]))
  ch=js(cp);gen=js(raw/'generation_evidence.json');meas=js(raw/'measurement_manifest.json');fr=js(raw/'freeze_handoff.json');rows=gen.get('row_artifact_chain') or [];access=meas.get('artifact_access_log') or []
  cand={x.get('candidate_sha256') for x in rows if x.get('candidate_sha256')};md={x.get('artifact_sha256') for x in access if x.get('artifact_sha256')};hits=sum(d in md for d in cand)
  clo=ch.get('generation_to_measurement_closure',{});summ=ch.get('summary',{})
  expected_refs=[(fr.get('manifest_reference'),fr.get('manifest_digest'))]
  for row in rows:expected_refs += [(row.get('prompt_reference'),row.get('prompt_sha256')),(row.get('draft_reference'),row.get('draft_sha256')),(row.get('candidate_reference'),row.get('candidate_sha256'))]
  expected_refs += [(x.get('artifact_reference'),x.get('artifact_sha256')) for x in access]
  actual_refs=[(r.get('artifact_reference'),r.get('artifact_sha256')) for e in ch.get('events',[]) for r in e.get('references',[])]
  reference_multiset_exact=Counter(expected_refs)==Counter(actual_refs)
  closure_rows=clo.get('rows',[]) if isinstance(clo.get('rows'),list) else []
  closure_rows_exact={x.get('candidate_sha256') for x in closure_rows if isinstance(x,dict)}==cand and len(closure_rows)==len(cand) and all(isinstance(x,dict) and x.get('referenced_in_measurement_access') is True for x in closure_rows)
  clo=ch.get('generation_to_measurement_closure',{});summ=ch.get('summary',{})
  absent=sum(1 for e in ch.get('events',[]) for r in e.get('references',[]) if r.get('byte_reverification') in ('absent','bytes_absent_from_round_dir'));non_synthetic_absent=sum(1 for e in ch.get('events',[]) for r in e.get('references',[]) if r.get('byte_reverification') in ('absent','bytes_absent_from_round_dir') and not (isinstance(r.get('artifact_reference'),str) and r['artifact_reference'].startswith('round7-freeze-input-sha256:')));mism=sum(1 for e in ch.get('events',[]) for r in e.get('references',[]) if r.get('byte_reverification')=='mismatch')
  synthetic=sum(1 for e in ch.get('events',[]) for r in e.get('references',[]) if isinstance(r.get('artifact_reference'),str) and r['artifact_reference'].startswith('round7-freeze-input-sha256:'))
  reqnull=sum(1 for e in ch.get('events',[]) if 'llm_request_id' in e and e.get('llm_request_id') is None)
  chains[lane]={'events_total':len(ch.get('events',[])),'generation_rows':len(rows),'measurement_access_entries':len(access),'candidate_digests_total':len(cand),'independent_closure_hits':hits,'producer_closure':{'candidate_digests_total':clo.get('candidate_digests_total'),'referenced_in_measurement':clo.get('referenced_in_measurement')},'producer_summary':summ,'byte_reverification':{'absent':absent,'non_synthetic_absent':non_synthetic_absent,'mismatch':mism,'synthetic_marker_absent':synthetic},'reference_multiset_exact':reference_multiset_exact,'closure_rows_exact':closure_rows_exact,'llm_request_id_null_markers':reqnull,'exact_chain_shape':ch.get('schema')=='mumei-demo.execution-log-chain/v0' and ch.get('round')==lane and isinstance(ch.get('events'),list)}
  if len(rows)!=rows_n or len(access)!=access_n or len(cand)!=cand_n or hits!=cand_n or clo.get('candidate_digests_total')!=cand_n or clo.get('referenced_in_measurement')!=cand_n or len(ch.get('events',[]))!=1+1+len(rows)+1+len(access) or mism or absent!=1 or non_synthetic_absent!=0 or synthetic!=1 or not reference_multiset_exact or not closure_rows_exact or not chains[lane]['exact_chain_shape']:problems.append(lane+' chain artifact mismatch')
 imp=js(base/'producer-artifacts/byte_import_verification.json');claims={'chain_summary':{k:v.get('chain_summary') for k,v in imp.get('lanes',{}).items()},'replay_status':imp.get('replay_closure',{}).get('status'),'never_captured':imp.get('never_captured'),'synthetic_markers':imp.get('synthetic_markers')}
 for lane in ('naturalistic','protection'):
  got=imp.get('lanes',{}).get(lane,{}).get('chain_summary',{});mine=chains[lane]
  if got.get('events_total')!=mine['events_total'] or got.get('byte_reverification_absent')!=1 or got.get('byte_reverification_mismatches')!=0:problems.append(lane+' byte import verification summary mismatch')
 if imp.get('replay_closure',{}).get('status')!='byte-complete' or not any('llm_request_id' in x for x in imp.get('never_captured',[])):problems.append('closure boundary metadata mismatch')
 assessment={'round7_producer_side_imported_bytes':'independently compared through consumer-created exact-commit digest/git-blob index: 642/650 entries match consumer-pilot pinned bundle bytes; 8 producer-side root-level files have no byte source in the consumer bundle (two per lane are duplicates of nested candidate files, two per lane are measurement metadata files)','chain_byte_gap_state':'file-byte absence gap is closed in the vendored #771 chain artifacts except one synthetic freeze-input digest marker per lane; llm_request_id remains never-captured null-marker gap','replay_environment_boundary':'byte-complete replay input availability is supported, but fresh exact-executor re-execution environment is not thereby established','post_hoc_boundary':'chain artifacts remain post-hoc additive normalization, not original capture','boundary':'chain-of-custody and byte-identity linkage evidence only; never correctness, measurement truth, approval, semantic equivalence, or outcome-quality evidence'}
 return {'schema':S,'surface':'round7 byte import closure','producer_import_index':imports,'chains':chains,'producer_verification_claims':claims,'producer_claim_assessment':assessment},problems
def validate(repo,artifact):
 try:d=js(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:e,p=scan(repo)
 except Exception as x:return {'outcome':'not_established','problems':['scan failed '+type(x).__name__]}
 if json.dumps(d,sort_keys=True,separators=(',',':'))!=json.dumps(e,sort_keys=True,separators=(',',':')):p.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.round7-byte-import-recheck-validation/v0','outcome':'verified' if not p else 'not_established','problems':p,'summary':{'import_entries':e['producer_import_index']['entries'],'consumer_byte_matches':e['producer_import_index']['consumer_byte_matches'],'chains':{k:{'events_total':v['events_total'],'closure_hits':v['independent_closure_hits'],'byte_reverification':v['byte_reverification']} for k,v in e['chains'].items()}},'boundary':e['producer_claim_assessment']['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();r=validate(a.repo,a.artifact);print(json.dumps(r,sort_keys=True));return 1 if r['problems'] else 0
if __name__=='__main__':raise SystemExit(main())
