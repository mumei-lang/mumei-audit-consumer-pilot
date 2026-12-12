#!/usr/bin/env python3
"""Independent consumer consistency re-check for Lane C runner retry evidence.

This validates byte pins and internal accounting consistency only. It never
executes producer scripts and never claims defect-detection quality,
correctness, adequacy, approval, semantic equivalence, or outcome quality.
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
SCHEMA='mumei-audit-consumer-pilot.lane-c-runner-log-recheck/v0'
ROOT=Path('evidence/lane-c-runner-log-recheck')
def strict(p):
 def hook(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=hook)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check_pin(root):
 problems=[];pin_path=root/ROOT/'PINNED_SOURCE.json'
 if ec.bundle_entry_gate(root/ROOT,'bundle',problems):return problems
 plp=ec.pinlist_read_closure(root/ROOT)
 if plp:return plp
 try:pin=strict(pin_path)
 except Exception:return ['PINNED_SOURCE.json: strict json unreadable']
 if pin.get('schema')!='mumei-audit-consumer-pilot.lane-c-runner-log-recheck-pin/v0':problems.append('pin schema mismatch')
 rows=pin.get('files');expected={};seen=set()
 if not isinstance(rows,list):problems.append('pin files not list');rows=[]
 for row in rows:
  if not isinstance(row,dict) or not isinstance(row.get('path'),str):problems.append('pin malformed row');continue
  if row['path'] in seen:problems.append('pin duplicate row '+row['path'])
  seen.add(row['path']);expected[row['path']]=row
 base=root/ROOT
 actual={str(p.relative_to(base)):p for d in ('producer-docs','runner-logs') for p in (base/d).rglob('*') if p.is_file()}
 for rel in sorted(set(expected)-set(actual)):problems.append('missing vendored file '+rel)
 for rel in sorted(set(actual)-set(expected)):problems.append('unpinned vendored file '+rel)
 for rel in sorted(set(expected)&set(actual)):
  erp=ec.pin_read_problems(base,rel)
  if erp:problems.extend(erp);continue
  b=actual[rel].read_bytes();row=expected[rel]
  if row.get('sha256')!=hashlib.sha256(b).hexdigest():problems.append('pin sha256 mismatch '+rel)
  if row.get('byte_count')!=len(b):problems.append('pin byte count mismatch '+rel)
 return problems
def parse_table(doc):
 rows={};duplicates=[]
 for line in doc.splitlines():
  m=re.match(r'\| ((?:py|rs|ts|sol|go)-\d\d-[^ |]+) \| (\d+\+?) \| ([^ |]+) \|([^|]*)\|',line)
  if m:
   spec,count,success,notes=m.groups()
   if spec in rows:duplicates.append(spec)
   else:rows[spec]={'counted_attempts_text':count,'counted_attempts':int(count.rstrip('+')),'minimum_only':count.endswith('+'),'successful_attempt_text':success,'notes':notes.strip()}
 return rows,duplicates
def parse_status(log,specs):
 out={}
 for spec in specs:
  events=[]
  for line in log.splitlines():
   if not line.startswith(spec+' '):continue
   rest=line[len(spec)+1:]
   m=re.match(r'(ok|fail) attempt(\d+)',rest)
   if m:events.append({'kind':m.group(1),'attempt':int(m.group(2)),'line':line})
   elif 'not_measured' in rest:events.append({'kind':'not_measured','attempt':None,'line':line})
   elif 'FAILED-FINAL' in rest:events.append({'kind':'failed_final','attempt':None,'line':line})
  invocations=sum(1 for e in events if e['kind'] in {'ok','fail'})
  oks=[e for e in events if e['kind']=='ok']
  first_ok_index=next((i for i,e in enumerate(events) if e['kind']=='ok'),None)
  post=sum(1 for e in events[first_ok_index+1:] if e['kind'] in {'ok','fail'}) if first_ok_index is not None else 0
  out[spec]={'raw_invocations':invocations,'raw_failures':sum(1 for e in events if e['kind']=='fail'),'success_events':len(oks),'success_attempt_numbers':[e['attempt'] for e in oks],'not_measured_markers':sum(1 for e in events if e['kind']=='not_measured'),'failed_final_markers':sum(1 for e in events if e['kind']=='failed_final'),'post_success_invocations':post,'event_sequence':''.join({'ok':'O','fail':'F','not_measured':'N','failed_final':'X'}[e['kind']] for e in events)}
 return out
def scan(root):
 # hard-stop: any outer contamination means zero bytes read under this root
 outer_gate=[]
 if ec.bundle_entry_gate(root/ROOT,'bundle',outer_gate):
  raise ValueError('bundle contamination — zero bytes read: '+'; '.join(outer_gate[:3]))
 problems=check_pin(root)
 base=root/ROOT;doc_path=base/'producer-docs/2026-12-06-lane-c-llm-remeasurement.md';logs=base/'runner-logs'
 try:doc=doc_path.read_text()
 except Exception:return {'schema':SCHEMA,'outcome':'not_established','problems':['analysis doc unreadable']},problems
 try:manifest=strict(logs/'MANIFEST.json')
 except Exception:manifest={};problems.append('runner MANIFEST strict json unreadable')
 files=manifest.get('files',{}) if isinstance(manifest.get('files'),dict) else {}
 actual={str(p.relative_to(logs)):p for p in logs.rglob('*') if p.is_file() and p.name!='MANIFEST.json'}
 for rel in sorted(set(files)-set(actual)):problems.append('runner manifest missing file '+rel)
 for rel in sorted(set(actual)-set(files)):problems.append('runner manifest unpinned file '+rel)
 for rel in sorted(set(files)&set(actual)):
  row=files[rel];p=actual[rel]
  if row.get('sha256')!=sha(p):problems.append('runner manifest sha256 mismatch '+rel)
  if row.get('bytes')!=len(p.read_bytes()):problems.append('runner manifest byte mismatch '+rel)
 try:status=(logs/'lanec-status.txt').read_text()
 except Exception:status='';problems.append('lanec-status unreadable')
 table,duplicate_specs=parse_table(doc)
 if len(table)!=21:problems.append('retry table row count mismatch')
 for spec in duplicate_specs:problems.append(spec+': duplicate retry table row')
 raw=parse_status(status,table)
 specimens=[];exact_matches=0;documented_unverified=[];plus_rows=0;measured=0;not_measured=[]
 for spec in sorted(table):
  t=table[spec];r=raw.get(spec,{});plus=t['minimum_only'];plus_rows+=plus
  success_text=t['successful_attempt_text'];is_not='not_measured' in t['notes'].lower() or success_text=='—'
  if is_not:not_measured.append(spec)
  else:measured+=1
  count_relation=None
  if plus:count_relation='minimum_claim_not_fully_covered_by_log' if r.get('raw_invocations',0)<=t['counted_attempts'] else 'raw_log_exceeds_minimum_claim'
  elif r.get('raw_invocations')==t['counted_attempts']:count_relation='exact_match';exact_matches+=1
  elif 'invocation-artifact' in t['notes']:count_relation='documented_invocation_artifact_difference';documented_unverified.append(spec)
  else:count_relation='divergent';problems.append(spec+': exact retry count diverges from raw status log')
  success_consistent=True
  if not is_not:
   if r.get('success_events')!=1:success_consistent=False;problems.append(spec+': success event count mismatch')
   if r.get('post_success_invocations')!=0:success_consistent=False;problems.append(spec+': invocation after first success')
   nums=r.get('success_attempt_numbers',[])
   if success_text=='1' and nums!=[1]:success_consistent=False;problems.append(spec+': first-attempt success mismatch')
   if success_text=='final' and not r.get('event_sequence','').endswith('O'):success_consistent=False;problems.append(spec+': final-success shape mismatch')
  elif r.get('success_events')!=0:problems.append(spec+': not_measured row has success event')
  specimens.append({'specimen':spec,'table_counted_attempts':t['counted_attempts'],'minimum_only':plus,'raw_log_invocations':r.get('raw_invocations'),'count_relation':count_relation,'successful_attempt_text':success_text,'success_attempt_numbers':r.get('success_attempt_numbers'),'not_measured':is_not,'not_measured_markers':r.get('not_measured_markers'),'post_success_invocations':r.get('post_success_invocations'),'event_sequence':r.get('event_sequence'),'notes':t['notes']})
 if measured!=16 or len(not_measured)!=5:problems.append('table completion split mismatch')
 if not re.search(r'of 21 specimens, 16\s+completed at least once within the retry budget and 5\s+never completed',doc):problems.append('analysis completion sentence mismatch')
 expected_nm={'rs-01-bank-core','sol-03-staking-rewards','go-01-inventory-api','go-03-auth-gateway','ts-03-invoice-cli'}
 if set(not_measured)!=expected_nm:problems.append('not_measured specimen set mismatch')
 result={'schema':SCHEMA,'surface':'Lane C vendored runner invocation logs','specimen_count':len(table),'completion':{'measured':measured,'not_measured':len(not_measured),'not_measured_specimens':not_measured},'retry_count_verification':{'exact_matches':exact_matches,'plus_minimum_rows':plus_rows,'documented_invocation_artifact_differences':documented_unverified,'post_success_invocations_total':sum(x['post_success_invocations'] or 0 for x in specimens)},'selection_effect':{'exactly_one_success_rows_in_vendored_log':sum(1 for x in specimens if not x['not_measured'] and len(x['success_attempt_numbers'] or [])==1),'not_measured_rows_without_success_in_vendored_log':sum(1 for x in specimens if x['not_measured'] and not x['success_attempt_numbers']),'no_post_success_invocations_in_vendored_log':all((x['post_success_invocations'] or 0)==0 for x in specimens)},'runner_manifest':{'files_pinned':len(files),'files_present':len(actual)},'producer_claim_assessment':{'retry_counts_independently_verifiable':{'fully_established':False,'partially_established':True,'reason':'15 exact rows match the vendored status log; 5 not_measured rows are explicit minimums because early invocations predate the log; py-01 has a documented invocation-artifact count difference'},'first_success_only_selection_disclosure':{'fully_established':False,'partially_established':all((x['post_success_invocations'] or 0)==0 for x in specimens),'reason':'the vendored log records no post-success invocations, but early measurement invocations predate the log, so measurement-wide first-success-only behavior is not byte-established'},'completion_split_disclosure':{'fully_established':measured==16 and len(not_measured)==5}},'specimens':specimens,'boundary':'independent consistency re-check only; vendored logs partially cover measurement phases; never defect detection quality, correctness, adequacy, approval, semantic equivalence, operational success, or outcome-quality evidence'}
 return result,problems
def validate(repo,artifact):
 problems=[]
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:e,ip=scan(repo)
 except Exception as x:return {'outcome':'not_established','problems':['scan failed: '+type(x).__name__]}
 problems.extend(ip)
 if json.dumps(d,sort_keys=True,separators=(',',':'))!=json.dumps(e,sort_keys=True,separators=(',',':')):problems.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.lane-c-runner-log-recheck-validation/v0','outcome':'verified' if not problems else 'not_established','problems':problems,'summary':{'specimen_count':e.get('specimen_count'),'completion':e.get('completion'),'retry_count_verification':e.get('retry_count_verification')},'boundary':e.get('boundary')}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();r=validate(a.repo,a.artifact);print(json.dumps(r,sort_keys=True));return 1 if r['problems'] else 0
if __name__=='__main__':raise SystemExit(main())
