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
S='mumei-audit-consumer-pilot.replay-sidecar-recheck/v0';R=Path('evidence/replay-sidecar-recheck');B=Path('evidence/iteration2-real-bundles')
Z3='a39c876972b15a059ebe005885e7cc419951cf17ce41a615585ce097cc2c1aa4';EX='b2bc9b01808087994dac7b1642237d6a32d21aa291e4bfaabb4ce01c9f5bfe7f'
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
 rows={};text=(root/R/'producer-docs/2026-12-06-replay-sidecar-reconstruction-validation.md').read_text()
 for line in text.splitlines():
  if not line.startswith('| round'):continue
  c=[x.strip() for x in line.strip('|').split('|')]
  if c[0]=='round':continue
  if len(c)<6 or c[0] in rows:raise ValueError('producer validation table malformed')
  pp=c[1].split()[0].split('/');rows[c[0]]={'port_count':int(pp[0]),'port_total':int(pp[1]),'ports_exact':len(pp)==2 and pp[0]==pp[1] and 'exact' in c[1],'rows_replayed':int(c[2]),'reproduced':int(c[3]),'diverged':int(c[4]),'not_established':int(c[5])}
 if set(rows)!={'round4','round5','round6'}:raise ValueError('producer validation table lane coverage mismatch')
 return rows
def replay_row_consistency(row):
 bad_match=False;matches=[];executed=True
 variants=row.get('variants',{}) if isinstance(row,dict) else {}
 for side in ('buggy','fixed'):
  v=variants.get(side,{})
  if v.get('match')!=(v.get('verdict')==v.get('expected')):bad_match=True
  matches.append(bool(v.get('match')))
  if v.get('replay')!='executed' or v.get('verdict') is None:executed=False
 expected_status='not_established' if not executed else ('reproduced' if all(matches) else 'diverged')
 return expected_status,bad_match

def scan(root):
 problems=[];base=root/R
 if ec.bundle_entry_gate(base,'bundle',problems):return {'schema':S,'surface':'replay sidecar reconstruction evidence','rounds':{}},problems
 plp=ec.pinlist_read_closure(base)
 if plp:return {'schema':S,'surface':'replay sidecar reconstruction evidence','rounds':{}},plp
 pin=js(base/'PINNED_SOURCE.json');pin_files=pin['files'];pin_paths=[x['path'] for x in pin_files];exp={x['path']:x for x in pin_files};act={str(x.relative_to(base)):x for d in ('producer-docs','manifests','reconstruction-reports') for x in (base/d).rglob('*') if x.is_file()}
 if len(pin_paths)!=len(set(pin_paths)):problems.append('duplicate pin path')
 for x in sorted(set(exp)^set(act)):problems.append('pin coverage mismatch '+x)
 for x in sorted(set(exp)&set(act)):
  erp=ec.pin_read_problems(base,x)
  if erp:problems.extend(erp);continue
  b=act[x].read_bytes()
  if exp[x]['sha256']!=hashlib.sha256(b).hexdigest() or exp[x]['byte_count']!=len(b):problems.append('pin digest mismatch '+x)
 try:claims=producer_table(root)
 except Exception as e:return {'schema':S,'surface':'replay sidecar reconstruction evidence','rounds':{},'producer_claim_assessment':{'boundary':'structural evidence-chain consistency only; producer validation table unreadable'}},['producer validation table unreadable '+type(e).__name__]
 rounds={};manifest=js(base/'reconstruction-reports/MANIFEST.json')
 for n in (4,5,6):
  name=f'round{n}';claim=claims[name];pc=claim['port_count'];rc=claim['rows_replayed'];rep=claim['reproduced'];div=claim['diverged'];ne=claim['not_established']
  m=js(base/'manifests'/f'{name}.json');rr_path=base/'reconstruction-reports'/f'{name}.replay-report.json';rr=js(rr_path);rows=[];report_files=sorted((root/B/name).glob('report*.json'))
  nc=[]
  if ec.bundle_entry_gate(root/B/name,'nested bundle',nc):
   raise ValueError('nested bundle contamination — never read: '+'; '.join(nc[:3]))
  nplp=ec.pinlist_read_closure(root/B/name)
  if nplp:raise ValueError('nested pinlist unreadable fail-closed: '+'; '.join(nplp))
  bundle_pin=js(root/B/name/'PINNED_SOURCE.json');bundle_paths=[x['path'] for x in bundle_pin.get('files',[])]
  if len(bundle_paths)!=len(set(bundle_paths)):problems.append('duplicate pinned source path')
  bundle_pm={x['path']:x.get('sha256') for x in bundle_pin.get('files',[])};report_pin_checks={}
  for f in report_files:
   x=js(f);rows+=x['rows'];rel=f.name;report_pin_checks[rel]=bundle_pm.get(rel)==sha(f)
  report_pin={'checked_files':sorted(report_pin_checks),'matches':sum(report_pin_checks.values()),'total':len(report_pin_checks),'complete':bool(report_pin_checks) and all(report_pin_checks.values())}
  keys={f"{x['cohort_key']['id']}/run{x['cohort_key']['run']}" for x in rows};ports=set(m['ports']);rowmap={f"{x['cohort_key']['id']}/run{x['cohort_key']['run']}":x for x in rows}
  replay_rows=rr.get('replay_rows',{});status_counts={s:sum(v.get('status')==s for v in replay_rows.values()) for s in ('reproduced','diverged','not_established')};expected_mismatches=[];status_mismatches=[];match_inconsistent=[]
  for k,v in replay_rows.items():
   derived,bad_match=replay_row_consistency(v)
   if v.get('status')!=derived:status_mismatches.append(k)
   if bad_match:match_inconsistent.append(k)
   src=rowmap.get(k)
   if not src or v.get('expected')!={'buggy':src['baseline_label_reference']['buggy_outcome'],'fixed':src['baseline_label_reference']['fixed_outcome']}:expected_mismatches.append(k)
  mf=manifest['reports'].get(name,{});rb=rr_path.read_bytes();ts3=[x for x in rows if x['cohort_key']['id']=='TS03-D09'];ts1=[x for x in rows if x['cohort_key']['id']=='TS01-D07' and x['cohort_key']['run']==2]
  diverged={k:v for k,v in replay_rows.items() if v.get('status')=='diverged'};ts3div={k:v for k,v in diverged.items() if k.startswith('TS03-D09/')};ts1div=diverged.get('TS01-D07/run2')
  rr_port_rows=rr.get('ports',{}).get('rows',{});port_mismatches=[];verified_port_rows=0
  for k,mp in m['ports'].items():
   rp=rr_port_rows.get(k)
   ok=bool(rp) and rp.get('status')=='verified' and rp.get('port_path')==mp.get('port_path_in_producer_repo')
   for side,fn in (('buggy','buggy.mm'),('fixed','fixed.mm')):
    chk=(rp or {}).get('checks',{}).get(fn,{});want=mp.get(side+'_mm_sha256');ok=ok and chk.get('status')=='verified' and chk.get('pin')==want and chk.get('actual')==want
   if not ok:port_mismatches.append(k)
   else:verified_port_rows+=1
  cov=rr.get('replay_coverage',{});cd=rr.get('closure_detail',{});expected_summary={'reproduced':status_counts['reproduced'],'diverged':status_counts['diverged'],'not_established':status_counts['not_established']}
  rec={'manifest_pin_matches':mf.get('sha256')==hashlib.sha256(rb).hexdigest() and mf.get('bytes')==len(rb),'manifest_path_matches':mf.get('path')==f'evidence/iteration2/replay_reconstruction/{name}.replay-report.json','manifest_summary_matches':mf.get('replay_summary')==rr.get('replay_summary'),'manifest_closure_matches':mf.get('closure_status')==rr.get('closure_status'),'round_matches':rr.get('round')==name,'schema':rr.get('schema'),'schema_exact':rr.get('schema')=='mumei-demo.replay-sidecar-reconstruction/v0','rows_replayed':len(replay_rows),'rows_replayed_expected':rc,'replay_row_keys_match_measurement_rows':set(replay_rows)==keys,'status_counts':status_counts,'status_vocabulary_exact':set(v.get('status') for v in replay_rows.values())<={'reproduced','diverged','not_established'},'row_statuses_match_variant_verdicts':not status_mismatches and not match_inconsistent,'row_status_mismatch_keys':status_mismatches,'variant_match_inconsistent_keys':match_inconsistent,'summary_matches_rows':rr.get('replay_summary')==expected_summary,'summary_matches_producer_claim':rr.get('replay_summary')=={'reproduced':rep,'diverged':div,'not_established':ne},'expected_rows_match_measurement_bytes':not expected_mismatches,'expected_mismatch_keys':expected_mismatches,'coverage_rows_replayed':cov.get('rows_replayed'),'coverage_matches_independent_rows':cov.get('port_rows_total')==pc and cov.get('rows_replayed')==len(replay_rows) and sorted(cov.get('port_rows_without_recorded_report_row',[]))==sorted(ports-keys),'frozen_plan_digest_matches':rr.get('frozen_plan_digest')==m.get('binding',{}).get('frozen_plan_digest'),'port_rows_match_sidecar':set(rr_port_rows)==ports,'port_pin_checks_complete':not port_mismatches,'port_pin_mismatch_keys':port_mismatches,'port_summary_matches':rr.get('ports',{}).get('summary')=={'verified_rows':verified_port_rows,'diverged_or_missing_rows':len(rr_port_rows)-verified_port_rows,'total':len(rr_port_rows)},'z3_report_pin_matches':rr.get('z3_runtime',{}).get('status')=='verified' and rr.get('z3_runtime',{}).get('expected_sha256')==rr.get('z3_runtime',{}).get('actual_sha256')==Z3,'executor_report_pin_matches':rr.get('executor_pin_sha256')==EX and rr.get('executor',{}).get('pin_sha256')==EX and bool(re.fullmatch(r'[0-9a-f]{64}',rr.get('executor',{}).get('actual_sha256') or '')) and rr.get('executor',{}).get('actual_sha256')!=EX,'closure_status':rr.get('closure_status'),'closure_fail_closed':rr.get('closure_status')=='fail_closed','closure_detail_matches':cd.get('ports_complete') is True and cd.get('z3_status')=='verified' and cd.get('replay_divergences')==status_counts['diverged']}
  rounds[name]={'measured_rows':m['measured_rows'],'port_count':len(ports),'port_count_expected':pc,'report_row_count':len(rows),'report_row_count_expected':rc,'report_rows_subset_of_ports':keys<=ports,'report_row_keys_unique':len(keys)==len(rows),'measurement_report_pin':report_pin,'z3_pin_matches':set(m['z3_runtime']['files'])=={'libz3.so','libz3.so.4'} and all(f.get('sha256')==Z3 and f.get('bytes')==34519280 for f in m['z3_runtime']['files'].values()),'executor_pin_matches':m['executor']['sha256']==EX,'ts03_d09_recorded_false_acceptance_count':sum(x['baseline_label_reference']['buggy_outcome']=='proven' and x['baseline_label_reference']['is_false_acceptance'] for x in ts3),'ts01_d07_run2_recorded':ts1[0]['baseline_label_reference'] if ts1 else None,'reconstruction_report':rec,'ts03_d09_replay_characterization':{'diverged_count':len(ts3div),'all_expected_buggy_proven':all(v['expected']['buggy']=='proven' for v in ts3div.values()),'all_replay_buggy_refuted':all(v['variants']['buggy']['verdict']=='refuted' for v in ts3div.values()),'false_acceptance_not_reproduced_shape_supported':bool(ts3div) and all(v['expected']['buggy']=='proven' and v['variants']['buggy']['verdict']=='refuted' for v in ts3div.values())},'ts01_d07_run2_correction':{'present_in_diverged':ts1div is not None,'expected_inconclusive_pair':bool(ts1div and ts1div['expected']=={'buggy':'inconclusive','fixed':'inconclusive'}),'replay_definite_refinement':bool(ts1div and ts1div['variants']['buggy']['verdict']=='refuted' and ts1div['variants']['fixed']['verdict']=='proven'),'false_acceptance_shape_supported':False},'replay_outcome_counts_independently_verifiable':True}
  checks=[claim['ports_exact'],len(ports)==pc,len(rows)==rc,m['measured_rows']==len(ports),keys<=ports,len(keys)==len(rows),report_pin['complete'],rounds[name]['z3_pin_matches'],rounds[name]['executor_pin_matches'],rec['manifest_pin_matches'],rec['manifest_path_matches'],rec['manifest_summary_matches'],rec['manifest_closure_matches'],rec['round_matches'],rec['schema_exact'],rec['rows_replayed']==rc,rec['replay_row_keys_match_measurement_rows'],rec['status_vocabulary_exact'],rec['row_statuses_match_variant_verdicts'],rec['summary_matches_rows'],rec['summary_matches_producer_claim'],rec['expected_rows_match_measurement_bytes'],rec['coverage_matches_independent_rows'],rec['frozen_plan_digest_matches'],rec['port_rows_match_sidecar'],rec['port_pin_checks_complete'],rec['port_summary_matches'],rec['z3_report_pin_matches'],rec['executor_report_pin_matches'],rec['closure_detail_matches'],rounds[name]['ts03_d09_replay_characterization']['diverged_count']==(5 if n==6 else 3),rec['closure_fail_closed']]
  if not all(checks):problems.append(name+' structural mismatch')
 assessment={'reconstruction_reports_committed':True,'replay_outcome_counts_independently_verifiable':True,'ts03_d09_false_acceptance_labels_supported':all(rounds[f'round{n}']['ts03_d09_recorded_false_acceptance_count']==(5 if n==6 else 3) for n in (4,5,6)),'ts03_d09_false_acceptance_not_reproduced_shape_supported':all(rounds[f'round{n}']['ts03_d09_replay_characterization']['false_acceptance_not_reproduced_shape_supported'] for n in (4,5,6)),'ts01_d07_run2_false_acceptance_claim_supported':False,'ts01_d07_run2_correction_supported':rounds['round6']['ts01_d07_run2_correction']['present_in_diverged'] and rounds['round6']['ts01_d07_run2_correction']['expected_inconclusive_pair'] and rounds['round6']['ts01_d07_run2_correction']['replay_definite_refinement'],'ts01_d07_run2_consumer_observation':rounds['round6']['ts01_d07_run2_recorded'],'producer_escalation_required':False,'boundary':'structural evidence-chain consistency and replay-count recomputation only; replay exactness remains behavioral proximity, not correctness, adequacy, defect-detection quality, approval, semantic equivalence, or outcome-quality evidence'}
 return {'schema':S,'surface':'replay sidecar reconstruction evidence','rounds':rounds,'producer_claim_assessment':assessment},problems
def validate(repo,artifact):
 try:d=js(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:e,p=scan(repo)
 except Exception as x:return {'outcome':'not_established','problems':['scan failed '+type(x).__name__]}
 if json.dumps(d,sort_keys=True,separators=(',',':'))!=json.dumps(e,sort_keys=True,separators=(',',':')):p.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.replay-sidecar-recheck-validation/v0','outcome':'verified' if not p else 'not_established','problems':p,'summary':{'producer_claim_assessment':e['producer_claim_assessment']},'boundary':e['producer_claim_assessment']['boundary']}
def main():
 a=argparse.ArgumentParser();a.add_argument('repo',type=Path);a.add_argument('artifact',type=Path);x=a.parse_args();r=validate(x.repo,x.artifact);print(json.dumps(r,sort_keys=True));return 1 if r['problems'] else 0
if __name__=='__main__':raise SystemExit(main())
