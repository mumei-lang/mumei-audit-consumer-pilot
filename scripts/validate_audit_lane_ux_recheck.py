#!/usr/bin/env python3
"""Consumer consistency re-check for verified/hypothesis audit-lane UX evidence."""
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
SCHEMA='mumei-audit-consumer-pilot.audit-lane-ux-recheck/v0';ROOT=Path('evidence/audit-lane-ux-recheck')
def strict(p):
 def h(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=h)
def scan(root):
 problems=[];base=root/ROOT
 if ec.bundle_entry_gate(base,'bundle',problems):return {'schema':SCHEMA},problems
 plp=ec.pinlist_read_closure(base)
 if plp:return {'schema':SCHEMA},plp
 try:pin=strict(base/'PINNED_SOURCE.json')
 except Exception:return {'schema':SCHEMA},['pin strict json unreadable']
 pin_rows=[r for r in pin.get('files',[]) if isinstance(r,dict)]
 pin_paths=[r['path'] for r in pin_rows if isinstance(r.get('path'),str)]
 if len(pin_paths)!=len(set(pin_paths)):problems.append('duplicate pinned source path — ambiguous registrations never trusted')
 exp={r['path']:r for r in pin_rows};actual={str(p.relative_to(base)):p for d in ('capture','producer-docs') for p in (base/d).rglob('*') if p.is_file() and p.name!='.gitattributes'}
 for x in sorted(set(exp)-set(actual)):problems.append('missing vendored file '+x)
 for x in sorted(set(actual)-set(exp)):problems.append('unpinned vendored file '+x)
 for x in sorted(set(exp)&set(actual)):
  erp=ec.pin_read_problems(base,x)
  if erp:problems.extend(erp);continue
  b=actual[x].read_bytes()
  if exp[x].get('sha256')!=hashlib.sha256(b).hexdigest():problems.append('pin sha256 mismatch '+x)
  if exp[x].get('byte_count')!=len(b):problems.append('pin byte mismatch '+x)
 cap=base/'capture';nested_plp=ec.pin_read_problems(base,'capture/pins.json')
 if nested_plp:return {'schema':SCHEMA},nested_plp
 pins=strict(cap/'pins.json');pinbad=[]
 for rel,row in pins.items():
  p=cap/rel
  rrp=ec.pin_read_problems(cap,rel)
  if rrp:pinbad.extend(rrp);continue
  if not p.exists():pinbad.append(rel+':missing');continue
  b=p.read_bytes();blob=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
  if row.get('sha256')!=hashlib.sha256(b).hexdigest() or row.get('bytes')!=len(b) or row.get('git_blob_sha')!=blob:pinbad.append(rel)
 capture_actual={str(p.relative_to(cap)) for p in cap.rglob('*') if p.is_file() and p.name not in {'pins.json','.gitattributes'}}
 if set(pins)!=capture_actual:problems.append('producer pin coverage mismatch')
 if pinbad:problems.append('producer pin mismatches '+','.join(pinbad))
 lanes={}
 for lane in ('deterministic','llm'):
  try:
   audit=strict(cap/lane/'audit.json');sarif=strict(cap/lane/'audit.sarif');harness=strict(cap/lane/'harness.json');exits=strict(cap/lane/'exit.json');valid=strict(cap/lane/'validation.json')
  except Exception:problems.append(lane+' strict json unreadable');continue
  findings=audit.get('findings',[]);tiers={}
  for f in findings:tiers[f.get('evidence_tier')]=tiers.get(f.get('evidence_tier'),0)+1
  summary=audit.get('finding_summary',{}).get('by_tier',{})
  results=[r for run in sarif.get('runs',[]) for r in run.get('results',[])]
  lanes[lane]={'json_tier_counts':{k:tiers.get(k,0) for k in ('verified_defect_evidence','llm_hypothesis','spec_refinement_candidate','spec_quality','unsupported_extraction','environment')},'summary_reconciled':all(summary.get(k,0)==tiers.get(k,0) for k in set(summary)|set(tiers)),'sarif_rows':[{'level':r.get('level'),'evidence_tier':r.get('properties',{}).get('mumei:evidence_tier')} for r in results],'cli_exit_refuted':harness.get('cli_exit'),'gate_exit_codes':harness.get('gate_exit_codes'),'sdk_call_count':len(harness.get('sdk_calls',[])),'sdk_calls_all_returned_temperature_zero':all(x.get('status')=='returned' and x.get('temperature')==0 and isinstance(x.get('temperature'),int) for x in harness.get('sdk_calls',[])),'audit_exit':exits.get('audit'),'validation_exit':exits.get('validation'),'validation_problem_count':len(valid.get('problems',[])),'validation_status':valid.get('status'),'verification_status':audit.get('verification_status'),'llm_usage_calls':(audit.get('llm_usage') or {}).get('calls',0),'stdout_bytes':len((cap/lane/'audit.stdout').read_bytes()),'stderr_bytes':len((cap/lane/'audit.stderr').read_bytes()),'validation_stderr_bytes':len((cap/lane/'validation.stderr').read_bytes()),'source_file':audit.get('source_file'),'report_tier_line':next((x for x in audit.get('report','').splitlines() if x.startswith('evidence_tiers:')),None)}
  if lanes[lane]['summary_reconciled'] is not True:problems.append(lane+' summary mismatch')
 d=lanes.get('deterministic',{});l=lanes.get('llm',{})
 checks={'deterministic_verified_not_hypothesis':d.get('json_tier_counts',{}).get('verified_defect_evidence')==1 and d.get('json_tier_counts',{}).get('llm_hypothesis')==0,'llm_hypothesis_not_verified':l.get('json_tier_counts',{}).get('llm_hypothesis')==1 and l.get('json_tier_counts',{}).get('verified_defect_evidence')==0,'sarif_deterministic_verified_error':d.get('sarif_rows')==[{'level':'error','evidence_tier':'verified_defect_evidence'}],'sarif_llm_hypothesis_error':l.get('sarif_rows')==[{'level':'error','evidence_tier':'llm_hypothesis'}],'gate_exits_match':d.get('gate_exit_codes')=={'high-confidence':1,'never':0,'refuted':1} and l.get('gate_exit_codes')=={'high-confidence':0,'never':0,'refuted':0},'validation_clean':all(lanes[x].get('validation_exit')==0 and lanes[x].get('validation_problem_count')==0 and lanes[x].get('validation_status')=='validated' for x in lanes),'audit_exit_matches_refuted_gate':all(lanes[x].get('audit_exit')==lanes[x].get('gate_exit_codes',{}).get('refuted') for x in lanes),'streams_empty':all(lanes[x].get('stdout_bytes')==0 and lanes[x].get('stderr_bytes')==0 and lanes[x].get('validation_stderr_bytes')==0 for x in lanes),'deterministic_sdk_blocked':d.get('sdk_call_count')==0,'llm_two_temperature_zero_calls':l.get('sdk_call_count')==2 and l.get('sdk_calls_all_returned_temperature_zero') is True}
 human_equal=(cap/'deterministic/human.txt').read_bytes()==(cap/'llm/human.txt').read_bytes();human=(cap/'deterministic/human.txt').read_text()
 ux={'human_outputs_byte_identical':human_equal,'default_human_omits_evidence_tier':'evidence_tier' not in human,'legacy_report_tier_lines_distinct':d.get('report_tier_line')!=l.get('report_tier_line'),'severity_not_provenance':d.get('sarif_rows',[{}])[0].get('level')==l.get('sarif_rows',[{}])[0].get('level')=='error'}
 for k,v in {**checks,**ux}.items():
  if v is not True:problems.append('check failed '+k)
 result={'schema':SCHEMA,'surface':'verified/hypothesis audit lane UX capture','capture_files_pinned':len(pins),'lanes':lanes,'observation_checks':checks,'ux_gap':ux,'evidence_boundary':'harness records and published output bytes are internally consistency-checked; network behavior is producer-recorded harness evidence, not independent live proof; never defect truth, correctness, adequacy, approval, operational success, or outcome-quality evidence'}
 return result,problems
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:e,p=scan(repo)
 except Exception as x:return {'outcome':'not_established','problems':['scan failed '+type(x).__name__]}
 if json.dumps(d,sort_keys=True,separators=(',',':'))!=json.dumps(e,sort_keys=True,separators=(',',':')):p.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.audit-lane-ux-recheck-validation/v0','outcome':'verified' if not p else 'not_established','problems':p,'summary':{'capture_files_pinned':e.get('capture_files_pinned'),'observation_checks':e.get('observation_checks'),'ux_gap':e.get('ux_gap')},'boundary':e.get('evidence_boundary')}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();r=validate(a.repo,a.artifact);print(json.dumps(r,sort_keys=True));return 1 if r['problems'] else 0
if __name__=='__main__':raise SystemExit(main())
