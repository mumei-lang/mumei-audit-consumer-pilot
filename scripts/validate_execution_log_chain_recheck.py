#!/usr/bin/env python3
"""Independent consumer re-check of iteration-2 execution-log chain linkage.

Reimplements the published assembly accounting from raw vendored evidence;
never executes the producer script. Chain-of-custody linkage only.
"""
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
S='mumei-audit-consumer-pilot.execution-log-chain-recheck/v0';R=Path('evidence/execution-log-chain-recheck');B=Path('evidence/iteration2-real-bundles')
LANES=[('round4','round4','round4'),('round5','round5','round5'),('round6','round6','round6'),('round7_naturalistic','round7/naturalistic','round7 naturalistic'),('round7_protection','round7/protection','round7 protection')]
def js(p):
 def h(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=h)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def producer_table(root):
 text=(root/R/'producer-docs/2026-12-06-execution-log-chain-assembly.md').read_text();rows={}
 for line in text.splitlines():
  if not line.startswith('| round'):continue
  cells=[x.strip() for x in line.strip('|').split('|')]
  if cells[0]=='round/lane':continue
  if len(cells)<5 or cells[0] in rows:raise ValueError('producer validation table malformed')
  closure=cells[4].split()[0].split('/');rows[cells[0]]={'events':int(cells[1]),'byte_mismatches':int(cells[2]),'bytes_absent':int(cells[3]),'closure_hit':int(closure[0]),'closure_total':int(closure[1])}
 return rows

def pin_check(root):
 p=[];base=root/R
 if ec.bundle_entry_gate(base,'bundle',p):return p
 plp=ec.pinlist_read_closure(base)
 if plp:return plp
 pin=js(base/'PINNED_SOURCE.json');pin_paths=[x['path'] for x in pin.get('files',[])]
 if len(pin_paths)!=len(set(pin_paths)):p.append('duplicate pinned source path')
 exp={x['path']:x for x in pin.get('files',[])};act={str(x.relative_to(base)):x for d in ('producer-docs','producer-scripts') for x in (base/d).rglob('*') if x.is_file()}
 for x in sorted(set(exp)^set(act)):p.append('pin coverage mismatch '+x)
 for x in sorted(set(exp)&set(act)):
  erp=ec.pin_read_problems(base,x)
  if erp:p.extend(erp);continue
  b=act[x].read_bytes()
  if exp[x].get('sha256')!=hashlib.sha256(b).hexdigest() or exp[x].get('byte_count')!=len(b):p.append('pin digest mismatch '+x)
 return p
def lane_scan(root,relpath,expected_events,producer_absent,expected_closure):
 base=root/B/relpath
 nested_contam=[]
 if ec.bundle_entry_gate(base,'nested bundle',nested_contam):raise ValueError('nested bundle contamination: '+'; '.join(nested_contam[:3]))
 nested_plp=ec.pinlist_read_closure(base)
 if nested_plp:raise ValueError('nested pinlist unreadable fail-closed: '+'; '.join(nested_plp))
 gen=js(base/'generation_evidence.json');meas=js(base/'measurement_manifest.json');fr=js(base/'freeze_handoff.json');pin=js(base/'PINNED_SOURCE.json');pin_paths=[x['path'] for x in pin.get('files',[])]
 if len(pin_paths)!=len(set(pin_paths)):raise ValueError('duplicate pinned source path')
 pm={x['path']:x.get('sha256') for x in pin.get('files',[])}
 source_names=['freeze_handoff.json','generation_evidence.json','measurement_manifest.json'];source_checks={rel:pm.get(rel)==sha(base/rel) for rel in source_names};source_pin={'checked_files':source_names,'matches':sum(source_checks.values()),'total':len(source_names),'complete':all(source_checks.values())}
 rows=gen.get('row_artifact_chain') or [];access=meas.get('artifact_access_log') or []
 refs=[{'reference':fr.get('manifest_reference'),'sha256':fr.get('manifest_digest'),'role':'freeze_manifest'}]
 for x in rows:
  refs += [{'reference':x.get('prompt_reference'),'sha256':x.get('prompt_sha256'),'role':'prompt'},{'reference':x.get('draft_reference'),'sha256':x.get('draft_sha256'),'role':'draft'},{'reference':x.get('candidate_reference'),'sha256':x.get('candidate_sha256'),'role':'candidate'}]
 refs += [{'reference':x.get('artifact_reference'),'sha256':x.get('artifact_sha256'),'role':'measurement_access'} for x in access]
 counts={'match':0,'pin_backed_match':0,'mismatch':0,'absent':0,'non_file_digest_marker':0,'digest_marker_match':0,'digest_marker_mismatch':0,'no_digest':0};missing=[];mism=[]
 for x in refs:
  ref=x.get('reference') or '';d=x.get('sha256')
  if not d:counts['no_digest']+=1;continue
  if re.match(r'^[A-Za-z0-9_.-]+-sha256:[0-9a-f]{64}$',ref):
   counts['non_file_digest_marker']+=1;counts['digest_marker_match' if ref.rsplit(':',1)[1]==d else 'digest_marker_mismatch']+=1;continue
  rel=ref.replace('artifact://','');p=base/rel
  rrp=ec.pin_read_problems(base,rel)
  if rrp:counts['mismatch']+=1;mism.append(ref+' (unreadable fail-closed)');continue
  if not p.is_file():counts['absent']+=1;missing.append(ref);continue
  if sha(p)!=d:counts['mismatch']+=1;mism.append(ref);continue
  counts['match']+=1
  if pm.get(rel)==d:counts['pin_backed_match']+=1
 cand={x.get('candidate_sha256') for x in rows if x.get('candidate_sha256')};md={x.get('artifact_sha256') for x in access if x.get('artifact_sha256')};hits=sum(d in md for d in cand)
 events=1+1+len(rows)+1+len(access)
 return {'events_total':events,'producer_reported_events':expected_events,'events_match_producer':events==expected_events,'generation_rows':len(rows),'measurement_access_entries':len(access),'byte_reverification':counts,'missing_references':missing,'mismatch_references':mism,'producer_reported_byte_absent':producer_absent,'generation_to_measurement_closure':{'candidate_digests_total':len(cand),'referenced_in_measurement':hits,'complete':len(cand)==hits==expected_closure},'unrecoverable_fields':{'llm_request_id_fields_present':sum('llm_request_id' in x for x in rows),'row_timestamp_fields_present':sum('timestamp' in x for x in rows),'llm_request_ids_unrecoverable':not any('llm_request_id' in x for x in rows)},'consumer_pin_files':len(pin.get('files',[])),'source_evidence_pin':source_pin}
def scan(root):
 # hard-stop: any outer contamination means zero bytes read under this root —
 # pin_check below re-runs the same gate defense-in-depth but control flow
 # never reaches it (or producer_table/lane_scan) when contaminated
 outer_gate=[]
 if ec.bundle_entry_gate(root/R,'bundle',outer_gate):
  raise ValueError('bundle contamination — zero bytes read: '+'; '.join(outer_gate[:3]))
 problems=pin_check(root);lanes={}
 try:claims=producer_table(root)
 except Exception as e:return {'schema':S,'surface':'iteration2 execution-log chain assembly','lanes':{},'producer_claim_assessment':{'boundary':'chain-of-custody linkage evidence only; producer validation table unreadable'}},['producer validation table unreadable '+type(e).__name__]
 expected_labels={x[2] for x in LANES}
 if set(claims)!=expected_labels:problems.append('producer validation table lane coverage mismatch')
 for name,rel,label in LANES:
  try:
   c0=claims[label];lanes[name]=lane_scan(root,rel,c0['events'],c0['bytes_absent'],c0['closure_total'])
   lanes[name]['producer_reported_byte_mismatches']=c0['byte_mismatches']
   lanes[name]['producer_closure_hit']=c0['closure_hit']
  except Exception as e:problems.append(name+' lane scan failed '+type(e).__name__);continue
  x=lanes[name];c=x['byte_reverification']
  if not x['events_match_producer'] or not x['generation_to_measurement_closure']['complete'] or c['mismatch'] or c['absent'] or c['no_digest'] or c['match']!=c['pin_backed_match'] or not x['source_evidence_pin']['complete'] or c['mismatch'] or c['digest_marker_mismatch']!=x['producer_reported_byte_mismatches'] or x['generation_to_measurement_closure']['referenced_in_measurement']!=x['producer_closure_hit']:problems.append(name+' chain consistency mismatch')
 r7n=lanes.get('round7_naturalistic',{}).get('byte_reverification',{});r7p=lanes.get('round7_protection',{}).get('byte_reverification',{})
 assessment={'producer_output_bytes_available_for_comparison':False,'rounds4_6_complete_file_byte_closure_supported':all(lanes.get(f'round{n}',{}).get('byte_reverification',{}).get('absent')==0 and lanes.get(f'round{n}',{}).get('byte_reverification',{}).get('mismatch')==0 for n in (4,5,6)),'round7_metadata_closure_supported':all(lanes.get(x,{}).get('generation_to_measurement_closure',{}).get('complete') for x in ('round7_naturalistic','round7_protection')),'round7_consumer_pin_byte_availability':{'naturalistic_file_reference_matches':r7n.get('match'),'protection_file_reference_matches':r7p.get('match'),'file_reference_absent_total':r7n.get('absent',1)+r7p.get('absent',1),'file_reference_mismatch_total':r7n.get('mismatch',1)+r7p.get('mismatch',1),'non_file_digest_marker_total':r7n.get('non_file_digest_marker',0)+r7p.get('non_file_digest_marker',0)},'round7_producer_absence_interpretation':'producer absence reporting is scoped to mumei-demo round directories; this consumer re-check does not treat it as absence from every pinned consumer channel','consumer_additional_finding':'round7 prompt/draft/candidate and measurement-referenced file bytes are present and pin-backed in the consumer-pilot vendored bundle even though they are absent from the producer mumei-demo round directories; the sole non-file reference per lane is a synthetic freeze-input digest marker, not a missing artifact file','llm_request_ids':'never captured at origin; consumer reimplementation confirms the row artifacts carry no request-id fields','boundary':'chain-of-custody linkage evidence only; byte availability in a pinned consumer bundle is not original-capture truth; never correctness, measurement truth, approval, semantic equivalence, or outcome-quality evidence'}
 return {'schema':S,'surface':'iteration2 execution-log chain assembly','lanes':lanes,'producer_claim_assessment':assessment},problems
def validate(repo,artifact):
 try:d=js(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:e,p=scan(repo)
 except Exception as x:return {'outcome':'not_established','problems':['scan failed '+type(x).__name__]}
 if json.dumps(d,sort_keys=True,separators=(',',':'))!=json.dumps(e,sort_keys=True,separators=(',',':')):p.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.execution-log-chain-recheck-validation/v0','outcome':'verified' if not p else 'not_established','problems':p,'summary':{'lanes':{k:{'events_total':v['events_total'],'byte_reverification':v['byte_reverification'],'closure':v['generation_to_measurement_closure']} for k,v in e['lanes'].items()},'producer_claim_assessment':e['producer_claim_assessment']},'boundary':e['producer_claim_assessment']['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();r=validate(a.repo,a.artifact);print(json.dumps(r,sort_keys=True));return 1 if r['problems'] else 0
if __name__=='__main__':raise SystemExit(main())
