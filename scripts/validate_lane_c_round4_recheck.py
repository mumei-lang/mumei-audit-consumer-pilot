#!/usr/bin/env python3
import argparse,hashlib,json
from pathlib import Path
S='mumei-audit-consumer-pilot.lane-c-round4-recheck/v0';R=Path('evidence/lane-c-round4-recheck');P=R/'producer'
def strict_bytes(b):
 def hook(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(b.decode(),object_pairs_hook=hook)
def strict(p):return strict_bytes(p.read_bytes())
def shab(b):return hashlib.sha256(b).hexdigest()
def sha(p):return shab(p.read_bytes())
def blobshab(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def exact(a,b):
 if type(a) is not type(b):return False
 if isinstance(a,dict):return a.keys()==b.keys() and all(exact(a[k],b[k]) for k in a)
 if isinstance(a,list):return len(a)==len(b) and all(exact(x,y) for x,y in zip(a,b))
 return a==b
def specname(path):
 s=str(path);i=s.find('specimens/')
 if i<0:raise ValueError('path lacks specimens')
 parts=s[i+len('specimens/'):].split('/')
 return '/'.join(parts[:2])
def counts(rows,names):
 return {k:sum(rows[n]['counts'][k] for n in names) for k in ['total','detected','function_flagged','missed']}
def detected_ids(rows,n):return sorted(d['id'] for d in rows[n]['defects'] if d.get('status')=='detected')
def local_manifest_path(prod,rel):
 if rel.startswith('artifacts/'):return prod/'coverage-round4'/rel[len('artifacts/'):]
 if rel.startswith('invocations/'):return prod/'invocations'/rel[len('invocations/'):]
 if rel in {'run.json','summary.json'}:return prod/'core'/rel
 return prod/rel
def extraction_profile(audit):
 es=audit['extraction_summary'];gap_kinds={};partial_verification={};file_counts={}
 gap_count=0
 for r in audit.get('file_results',[]):
  st=r.get('extraction_status');file_counts[st]=file_counts.get(st,0)+1
  if st=='partial':partial_verification[r.get('verification_status')]=partial_verification.get(r.get('verification_status'),0)+1
  for g in r.get('spec_extraction_gaps') or []:
   key=(g.get('kind'),g.get('action'));gap_kinds[str(key)]=gap_kinds.get(str(key),0)+1;gap_count+=1
 return {'directory_status':es.get('status'),'file_status_counts':es.get('full_count') is not None and {'full':es.get('full_count',0),'partial':es.get('partial_count',0),'failed':es.get('failed_count',0)} or file_counts,'spec_extraction_gaps':gap_count,'gap_kinds':gap_kinds,'partial_verification_status_counts':partial_verification}
def compute(repo):
 root=repo/R;prod=root/'producer';problems=[];pin={}
 for line in (root/'CONSUMER_PINLIST.sha256').read_text().splitlines():
  h,b,rel=line.split(maxsplit=2)
  if rel in pin:problems.append('duplicate consumer pinlist entry '+rel)
  pin[rel]=(h,int(b))
 actual={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p.name not in {'CONSUMER_PINLIST.sha256','.gitattributes'}}
 if set(pin)!=actual:problems.append('consumer pinlist file set mismatch')
 for rel,(h,b) in pin.items():
  p=root/rel
  if not p.is_file() or sha(p)!=h or len(p.read_bytes())!=b:problems.append('consumer pinlist mismatch '+rel)
 manpath=prod/'core/MANIFEST.sha256';manifest={}
 for line in manpath.read_text().splitlines():
  h,b,rel=line.split(maxsplit=2)
  if rel in manifest:problems.append('duplicate producer manifest entry '+rel)
  manifest[rel]=(h,int(b))
 for rel,(h,b) in manifest.items():
  p=local_manifest_path(prod,rel)
  if not p.is_file() or sha(p)!=h or len(p.read_bytes())!=b:problems.append('producer manifest mismatch '+rel)
 actual_artifacts={'artifacts/'+str(p.relative_to(prod/'coverage-round4')) for p in (prod/'coverage-round4').rglob('*') if p.is_file()}
 actual_invocations={'invocations/'+str(p.relative_to(prod/'invocations')) for p in (prod/'invocations').rglob('*') if p.is_file()}
 expected_noncore=actual_artifacts|actual_invocations|{'run.json','summary.json'}
 if set(manifest)!=expected_noncore:problems.append('producer manifest file set mismatch')
 run=strict(prod/'core/run.json');summary=strict(prod/'core/summary.json');report_bytes=(prod/'core/2026-12-06-lane-c-round4-remeasurement.md').read_bytes();report=report_bytes.decode();norm=' '.join(report.split())
 core_pin_checks={'manifest_sha256':sha(manpath)=='558f97aee9623ab0b03f4a950c3688062ecd63d821ae0605a7842c890aa3fbda','manifest_bytes':len(manpath.read_bytes())==21136,'summary_sha256':sha(prod/'core/summary.json')=='a023b2283dd1b9ab18dc0f2ab70d9207090a8e8b7e0ca02f8dbf6ed0296433e1','summary_bytes':len((prod/'core/summary.json').read_bytes())==52401,'run_sha256':sha(prod/'core/run.json')=='925c028d96156854db0718e233fa0132ae5a3c2aa215bbfeb6c4a2f0037621cd','run_bytes':len((prod/'core/run.json').read_bytes())==2130,'report_sha256':shab(report_bytes)=='3c22e3be641f6f5e0bdf9224a8d6ca27c880374338a9fa78d08047bd8a4c4d99','report_bytes':len(report_bytes)==35504}
 if not all(core_pin_checks.values()):problems.append('core evidence digest pin mismatch')
 inputs={};input_mismatches=[]
 for e in summary['inputs']:
  p=prod/'coverage-inputs'/e['label']/(e['sha256']+'.json')
  if not p.is_file() or sha(p)!=e['sha256'] or len(p.read_bytes())!=e['bytes'] or blobshab(p.read_bytes())!=e['git_blob']:
   input_mismatches.append(e['label']+' '+e['path'])
   continue
  inputs[(e['label'],e['path'])]=strict(p)
 if input_mismatches:problems.append('comparison input byte mismatch')
 r4={}
 for p in (prod/'coverage-round4/specimens').glob('*/*/coverage.json'):
  rel=str(p.relative_to(prod/'coverage-round4'));want=manifest.get('artifacts/'+rel)
  if not want or sha(p)!=want[0] or len(p.read_bytes())!=want[1]:problems.append('round4 coverage manifest mismatch '+rel)
  r4[specname(p)]=strict(p)
 spec_paths=run['protocol']['specimens'];names=[x.split('specimens/',1)[1] for x in spec_paths]
 if sorted(names)!=sorted(r4):problems.append('round4 coverage specimen set mismatch')
 inv=[];all_stderr_empty=True;total_seconds=0.0
 for sp,n in zip(spec_paths,names):
  ap=prod/'invocations'/sp/'attempts.jsonl';rows=[strict_bytes((x+'\n').encode()) for x in ap.read_text().splitlines()]
  ok=len(rows)==1 and rows[0].get('attempt')==1 and rows[0].get('outcome')=='success' and rows[0].get('exit_code')==0 and rows[0].get('specimen')==sp
  for stream in ['stdout','stderr']:
   f=prod/'invocations'/sp/('attempt-01.'+stream)
   ok=ok and f.is_file() and sha(f)==rows[0].get(stream+'_sha256')
   if stream=='stderr':all_stderr_empty=all_stderr_empty and f.read_bytes()==b''
  if not ok:problems.append('invocation evidence mismatch '+n)
  total_seconds+=rows[0].get('seconds',0)
  inv.append({'specimen':n,'attempts':len(rows),'first_attempt_success':ok,'seconds':rows[0].get('seconds')})
 def inp(label,n):
  matches=[v for (l,path),v in inputs.items() if l==label and specname(path)==n]
  if len(matches)!=1:raise ValueError('comparison input match failure '+label+' '+n)
  return matches[0]
 coh={k:[x.split('specimens/',1)[1] for x in v['specimens']] for k,v in summary['cohorts'].items()}
 A=coh['prior_not_measured_vs_baseline'];B=coh['round4_vs_baseline_symmetric'];Cp=coh['round4_vs_round1_symmetric'];Rr=coh['round4_vs_round2_symmetric'];alln=sorted(r4)
 series={}
 for key,names,label in [
  ('A_baseline',A,'baseline'),('A_round2',A,'round2'),('A_round4',A,None),
  ('B_baseline',B,'baseline'),('B_round2',B,'round2'),('B_round4',B,None),
  ('Cp_round1',Cp,'round1'),('Cp_round2',Cp,'round2'),('Cp_round4',Cp,None),
  ('R_round2',Rr,'round2'),('R_round4',Rr,None),('D_round4',alln,None)]:
  rows=r4 if label is None else {n:inp(label,n) for n in names}
  series[key]=counts(rows,names)
 expected={'A_baseline':[6,54],'A_round2':[20,54],'A_round4':[19,54],'B_baseline':[12,171],'B_round2':[45,171],'B_round4':[43,171],'Cp_round1':[25,122],'Cp_round2':[25,122],'Cp_round4':[24,122],'R_round2':[45,176],'R_round4':[43,176],'D_round4':[43,176]}
 value_match={k:[series[k]['detected'],series[k]['total']]==v for k,v in expected.items()}
 if not all(value_match.values()):problems.append('cohort aggregate mismatch')
 diff={};same_count=0
 for n in Rr:
  before=detected_ids({n:inp('round2',n)},n);after=detected_ids(r4,n)
  if before==after:same_count+=1
  else:diff[n]={'gained':sorted(set(after)-set(before)),'lost':sorted(set(before)-set(after))}
 expected_diff={'go/go-01-inventory-api':{'gained':['GO01-D03'],'lost':[]},'python/py-04-doc-vault':{'gained':[],'lost':['PY04-D10']},'solidity/sol-02-auction':{'gained':['SOL02-D04'],'lost':[]},'typescript/ts-01-task-board':{'gained':[],'lost':['TS01-D07']},'typescript/ts-03-invoice-cli':{'gained':[],'lost':['TS03-D03','TS03-D04']}}
 detected_comparison={'same_id_specimens':same_count,'differing_specimens':diff,'matches_reported':same_count==16 and exact(diff,expected_diff)}
 if not detected_comparison['matches_reported']:problems.append('round2-round4 detected-id comparison mismatch')
 audit_profiles={};llm_calls=[];llm_call_counts={};fixed_reviewed_status={};planted_finding_counts={};fixed_false_alarm={};fixed_unfiltered={}
 for n in sorted(r4):
  base=prod/'coverage-round4/specimens'/n
  variants={'planted':base/'audit.json'}
  if (base/'fixed/audit.json').is_file():variants['fixed']=base/'fixed/audit.json'
  audit_profiles[n]={}
  for variant,ap in variants.items():
   a=strict(ap);audit_profiles[n][variant]=extraction_profile(a);calls=(a.get('llm_usage') or {}).get('calls',0);llm_calls.append(calls);llm_call_counts[n+'/'+variant]=calls
  for k,v in (r4[n].get('finding_counts') or {}).items():planted_finding_counts[k]=planted_finding_counts.get(k,0)+v
  fx=r4[n].get('fixed')
  if fx:
   for f in fx.get('findings',[]):fixed_reviewed_status[f.get('status')]=fixed_reviewed_status.get(f.get('status'),0)+1
  for fk,fnames in [('R',Rr),('B',B),('Cp',Cp),('A',A)]:
   if n in fnames:
    fixed_false_alarm[fk]=fixed_false_alarm.get(fk,0)+(fx or {}).get('false_alarms',0)
    fixed_unfiltered[fk]=fixed_unfiltered.get(fk,0)+sum((fx or {}).get('non_code_kind_counts',{}).values())
 summary_row_mismatches=[];summary_rows={x['specimen'].split('specimens/',1)[1]:x for x in summary.get('rows',[])}
 if sorted(summary_rows)!=sorted(r4):summary_row_mismatches.append('specimen set')
 for n,row in summary_rows.items():
  if n not in r4:continue
  c=r4[n]['counts'];got=row.get('round4') or {}
  for k in ['detected','total','function_flagged','missed']:
   if got.get(k)!=c[k]:summary_row_mismatches.append(n+' round4 '+k)
  fx=r4[n].get('fixed');fa=(fx or {}).get('false_alarms')
  if got.get('fixed_false_alarms_raw')!=fa:summary_row_mismatches.append(n+' fixed false alarms')
  if row.get('attempts')!=1 or row.get('success_attempt')!=1 or row.get('status')!='measured':summary_row_mismatches.append(n+' completion fields')
  for variant,key in [('planted','extraction'),('fixed','extraction_fixed')]:
   if variant in audit_profiles[n] and row.get(key):
    ep=audit_profiles[n][variant];rp=row[key]
    if rp.get('directory_status')!=ep['directory_status'] or rp.get('spec_extraction_gaps')!=ep['spec_extraction_gaps']:summary_row_mismatches.append(n+' '+variant+' extraction')
 if summary_row_mismatches:problems.append('producer summary row mismatch')
 def agg_profiles(variant):
  ds={};gaps=0;gapkinds={};partialv={};filecounts={};partials=[]
  for n,x in audit_profiles.items():
   if variant not in x:continue
   p=x[variant];ds[p['directory_status']]=ds.get(p['directory_status'],0)+1;gaps+=p['spec_extraction_gaps']
   if p['directory_status']=='partial':partials.append(n)
   for d in [p['gap_kinds'],p['partial_verification_status_counts'],p['file_status_counts']]:
    for k,v in d.items():
     out=gapkinds if d is p['gap_kinds'] else partialv if d is p['partial_verification_status_counts'] else filecounts
     out[k]=out.get(k,0)+v
  return {'reports':sum(ds.values()),'directory_status_counts':ds,'spec_extraction_gaps':gaps,'gap_kinds':gapkinds,'partial_specimens':sorted(partials),'partial_verification_status_counts':partialv,'file_extraction_status_counts':filecounts}
 extraction={'planted':agg_profiles('planted'),'fixed':agg_profiles('fixed')}
 extraction['combined']={'spec_extraction_gaps':extraction['planted']['spec_extraction_gaps']+extraction['fixed']['spec_extraction_gaps'],'partial_file_verification_status_counts':{k:extraction['planted']['partial_verification_status_counts'].get(k,0)+extraction['fixed']['partial_verification_status_counts'].get(k,0) for k in set(extraction['planted']['partial_verification_status_counts'])|set(extraction['fixed']['partial_verification_status_counts'])},'all_gaps_garbled_clause_not_extracted':set(extraction['planted']['gap_kinds'])|set(extraction['fixed']['gap_kinds'])=={str(('garbled_comparison_operators','clause_not_extracted'))}}
 expected_fa={'R':423,'B':423,'Cp':239,'A':184};expected_raw={'R':426,'B':426,'Cp':241,'A':185}
 false_alarm_accounting={'runner_false_alarms_after_committed_reviews':fixed_false_alarm,'unfiltered_noncode_finding_count':fixed_unfiltered,'fixed_reviewed_status_counts':fixed_reviewed_status,'review_adjustment_R':fixed_unfiltered['R']-fixed_false_alarm['R'],'matches_reported':fixed_false_alarm==expected_fa and fixed_unfiltered==expected_raw and fixed_reviewed_status=={'unreviewed':423,'real':3}}
 if not false_alarm_accounting['matches_reported']:problems.append('fixed false-alarm accounting mismatch')
 expected_planted_counts={'total':431,'defect_evidence':46,'real':5,'false_positive':3,'unreviewed':377}
 planted_counts_match=planted_finding_counts==expected_planted_counts
 if not planted_counts_match:problems.append('planted finding-count accounting mismatch')
 operator=strict(root/'operator-rule-comment.json');pre=(root/'preregistration.md').read_text();prenorm=' '.join(pre.split())
 operator_checks={'comment_id':operator.get('id')==7458501972,'created_before_run':operator.get('created_at')=='2026-12-06T13:51:18Z' and run['started_at']=='2026-12-06T13:51:24Z','provider_error_void_rule':'HTTP 401/402/403/429/5xx' in operator.get('body',''),'no_llm_void_rule':'no LLM calls recorded' in operator.get('body',''),'whole_round_void':'the whole round is void' in operator.get('body','')}
 preflight_status='producer_reported_not_independently_byte_established'
 analysis_doc={'headline_values':all(x in norm for x in ['45/176 (25.6%)','43/176 (24.4%)','12/171 (7.0%)','43/171 (25.1%)','25/122 (20.5%)','24/122 (19.7%)','6/54 (11.1%)','19/54 (35.2%)']),'temperature_confound_disclosed':'difference combines temperature 0' in norm and "doesn't attribute the difference to temperature" in norm,'temperature_zero_nonreproducibility_disclosed':'Temperature 0 did not make the hosted model reproducible' in norm,'round3_void_excluded':'round 3, which was void' in norm and "none of round 3's numbers" in norm,'operator_rule_disclosed':'Operator void rule' in norm and 'Neither condition occurred' in norm,'adjudication_deviation_disclosed':'committed `scoreboard/adjudications.json`' in norm and 'fully raw figure' in norm,'preflight_reported':'returned HTTP 200 at 2026-12-06T13:51:23Z' in norm,'digest_pins_present':all(x in norm for x in ['558f97aee9623ab0b03f4a950c3688062ecd63d821ae0605a7842c890aa3fbda','a023b2283dd1b9ab18dc0f2ab70d9207090a8e8b7e0ca02f8dbf6ed0296433e1','925c028d96156854db0718e233fa0132ae5a3c2aa215bbfeb6c4a2f0037621cd']),'secrets_absent':'sk-or-' not in report,'v074_readiness_boundary':'v0.7.4 readiness evidence' in norm}
 required_analysis=['headline_values','temperature_confound_disclosed','temperature_zero_nonreproducibility_disclosed','round3_void_excluded','operator_rule_disclosed','adjudication_deviation_disclosed','preflight_reported','digest_pins_present','secrets_absent','v074_readiness_boundary']
 if not all(analysis_doc[k] for k in required_analysis):problems.append('analysis doc consistency mismatch')
 if not all(operator_checks.values()):problems.append('operator rule comment mismatch')
 if 'response is not recorded beyond the status code' not in prenorm or 'Round 3 is void and is not a comparison partner' not in prenorm:problems.append('preregistration consistency mismatch')
 pin_values={'mumei_agent_commit':run['pins']['mumei_agent_commit'],'mumei_commit':run['pins']['mumei_commit'],'mumei_demo_commit':run['pins']['mumei_demo_commit'],'llm_model':run['pins']['llm_model'],'llm_temperature_pin':run['pins']['llm_temperature'],'protocol_llm_temperature':run['protocol']['llm_temperature'],'llm_base_url_host':run['pins']['llm_base_url_host'],'llm_key_set':run['pins']['llm_key_set'],'openai_api_key_set':run['pins']['openai_api_key_set']}
 pin_checks={'mumei_agent_commit':pin_values['mumei_agent_commit']=='f971acceda5001676d0084606ad6fd69eb337786','mumei_commit':pin_values['mumei_commit']=='fb5b4652fe9f80d6159bcbdb1fe71e654f8c31b3','mumei_demo_commit':pin_values['mumei_demo_commit']=='abeeccb0c46b46d44e8569accb87493b3f6b926d','model':pin_values['llm_model']=='openai/gpt-6-luna','temperature_zero_numeric':run['protocol']['llm_temperature']==0.0 and run['pins']['llm_temperature']=='0','endpoint_host':pin_values['llm_base_url_host']=='openrouter.ai','key_booleans':pin_values['llm_key_set'] is True and pin_values['openai_api_key_set'] is False}
 if not all(pin_checks.values()):problems.append('run pin mismatch')
 scan_hits=0
 for p in prod.rglob('*'):
  if p.is_file() and b'sk-or-' in p.read_bytes():scan_hits+=1
 completion={'specimens':len(names),'all_first_attempt_success':all(x['first_attempt_success'] for x in inv),'attempts_total':sum(x['attempts'] for x in inv),'failed_invocations':sum(1 for x in inv if not x['first_attempt_success']),'stderr_empty_count':sum(1 for sp in spec_paths if (prod/'invocations'/sp/'attempt-01.stderr').read_bytes()==b''),'invocations':inv,'runner_seconds_total_rounded':round(total_seconds,1),'longest_specimen_seconds':max(x['seconds'] for x in inv),'audit_reports_with_llm_calls':sum(1 for x in llm_calls if x>0),'audit_reports_total':len(llm_calls),'total_llm_calls':sum(llm_calls),'min_llm_calls_per_report':min(llm_calls),'max_llm_calls_per_report':max(llm_calls),'llm_call_counts_by_report':llm_call_counts,'run_window_utc':[run['started_at'],run['ended_at']]}
 completion['matches_reported']=completion['specimens']==21 and completion['attempts_total']==21 and completion['failed_invocations']==0 and completion['stderr_empty_count']==21 and completion['audit_reports_with_llm_calls']==37 and completion['audit_reports_total']==37 and completion['total_llm_calls']==169 and completion['min_llm_calls_per_report']==2 and completion['max_llm_calls_per_report']==9 and completion['runner_seconds_total_rounded']==4734.7 and completion['longest_specimen_seconds']==447.9
 if not completion['matches_reported']:problems.append('completion accounting mismatch')
 extraction['matches_reported']=extraction['planted']['directory_status_counts']=={'full_success':14,'partial':7} and extraction['fixed']['directory_status_counts']=={'full_success':10,'partial':6} and extraction['combined']['spec_extraction_gaps']==44 and extraction['combined']['partial_file_verification_status_counts']=={'unverifiable':14} and extraction['combined']['all_gaps_garbled_clause_not_extracted']
 if not extraction['matches_reported']:problems.append('extraction profile mismatch')
 patchpath=root/'demo-792.patch';patchinfo={'present':patchpath.is_file()}
 if patchpath.is_file():patchinfo.update({'merge_commit':'dfafcf3fbb736d58081aafc60963f59e5b5b0e92','sha256':sha(patchpath),'bytes':len(patchpath.read_bytes())})
 patchinfo['matches_expected']=patchinfo.get('sha256')=='4dc283a4b87470ebdce8183135f801e3d6b01bfa6c5b0f183c5b865e4b9c2f97' and patchinfo.get('bytes')==4535228
 if not patchinfo['present'] or not patchinfo['matches_expected']:problems.append('producer patch digest pin mismatch')
 result={'schema':S,'producer_patch':patchinfo,'evidence_integrity':{'producer_manifest_sha256':sha(manpath),'producer_manifest_bytes':len(manpath.read_bytes()),'producer_manifest_entries':len(manifest),'comparison_inputs':len(summary['inputs']),'comparison_input_mismatches':input_mismatches,'consumer_pinlist_entries':len(pin),'manifest_exact':not any('producer manifest' in x for x in problems),'provider_key_prefix_scan_hits':scan_hits,'core_pin_checks':core_pin_checks},'run':{'started_at':run['started_at'],'ended_at':run['ended_at'],'specimens':len(names),'pins':pin_values,'pin_checks':pin_checks},'completion':completion,'cohorts':{k:series[k]|{'matches_reported_value':value_match[k]} for k in expected},'detected_id_comparison_round2_round4':detected_comparison,'extraction':extraction,'false_alarm_accounting':false_alarm_accounting,'planted_finding_counts':planted_finding_counts,'planted_finding_counts_match':planted_counts_match,'summary_rows':{'rows':len(summary_rows),'mismatches':summary_row_mismatches,'exact':not summary_row_mismatches},'operator_rule':operator_checks,'preflight_http200':preflight_status,'analysis_doc':analysis_doc,'boundary':'independent byte pinning, completion accounting, cohort aggregation, extraction accounting and disclosure consistency only; never Lane C measurement truth, implementation correctness, audit adequacy, statistical significance, approval, semantic equivalence, lane reliability, productivity, or outcome-quality evidence'}
 if scan_hits:problems.append('provider key prefix scan hit')
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.lane-c-round4-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'specimens':e['completion']['specimens'],'attempts_total':e['completion']['attempts_total'],'R_round4':[e['cohorts']['R_round4']['detected'],e['cohorts']['R_round4']['total']],'R_round2':[e['cohorts']['R_round2']['detected'],e['cohorts']['R_round2']['total']],'audit_reports_with_llm_calls':e['completion']['audit_reports_with_llm_calls'],'preflight_http200':e['preflight_http200']},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
