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
S='mumei-audit-consumer-pilot.lane-c-llm-remeasurement-recheck/v0'
BASE=Path('evidence/lane-c-llm-remeasurement/2026-12-06')
BASELINE_DOC=Path('evidence/benchmark-recheck-preparation/producer-docs/AUDIT_SUMMARY_WITH_LLM.md')
BASELINE_COHORT=['go-01-inventory-api','go-02-logscan-cli','go-03-auth-gateway','py-01-expense-tracker','py-02-report-cli','py-03-ledger-api','py-04-doc-vault','rs-01-bank-core','rs-02-kv-server','rs-03-matrix-tool','sol-01-token-vault','sol-02-auction','sol-03-staking-rewards','ts-01-task-board','ts-02-url-shortener','ts-03-invoice-cli']
NOT_MEASURED=['go-01-inventory-api','go-03-auth-gateway','rs-01-bank-core','sol-03-staking-rewards','ts-03-invoice-cli']
def strict(p):
 def hook(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=hook)
def digest_pin_status(root,doc):
 pairs=re.findall(r'- `([^`]+)`:\s*`([0-9a-f]{64})`',doc);rows=[];problems=[]
 for path,want in pairs:
  p=root/'producer-artifacts'/path
  if not p.is_file() and path.startswith('docs/'):p=root/'producer-artifacts'/path
  got=None if not p.is_file() else hashlib.sha256(p.read_bytes()).hexdigest()
  rows.append({'path':path,'documented_sha256':want,'actual_sha256':got,'match':got==want})
  if got!=want:problems.append('digest pin mismatch '+path)
 return rows,problems
def baseline_rows(repo):
 # the baseline doc lives in an independent evidence tree
 # (evidence/benchmark-recheck-preparation), outside the lane-c remeasurement
 # root — the lane-c gate cannot cover it, so the baseline tree gets its own
 # entry gate and the doc read its own closure; contamination here is a
 # fail-closed raise, never a silent read
 baseline_root=repo/'evidence/benchmark-recheck-preparation'
 contam=[]
 if ec.bundle_entry_gate(baseline_root,'baseline tree',contam):
  raise ValueError('baseline tree contamination — never read: '+'; '.join(contam[:3]))
 doc_rel='producer-docs/AUDIT_SUMMARY_WITH_LLM.md'
 drp=ec.pin_read_problems(baseline_root,doc_rel)
 if drp:raise ValueError('baseline doc unreadable fail-closed: '+'; '.join(drp))
 text=(repo/BASELINE_DOC).read_text();out={}
 for line in text.splitlines():
  m=re.match(r'\| \[([^\]]+)\]\([^)]*\) \| (\d+) \| (\d+) \| (\d+) \| (\d+) \| \d+/\d+ \|',line)
  if m:out[m.group(1)]={'total':int(m.group(2)),'detected':int(m.group(3)),'function_flagged':int(m.group(4)),'missed':int(m.group(5))}
 total=re.search(r'^\| \*\*Total\*\* \| \*\*171\*\* \| \*\*(\d+)\*\* \| \*\*53\*\* \| \*\*106\*\* \|',text,re.MULTILINE)
 return out,int(total.group(1)) if total else -1
def coverage_rows(root):
 out={}
 for p in (root/'producer-artifacts/specimens').glob('*/*/audit/with-llm/coverage.json'):
  d=strict(p);fixed=d.get('fixed',{});fc=fixed.get('finding_counts',{'total':0,'defect_evidence':0,'real':0,'false_positive':0,'unreviewed':0})
  out[d['specimen']]={'language':d['language'],'counts':d['counts'],'generated_at':d['meta']['generated_at'],'fixed_false_alarms':fixed.get('false_alarms',0),'finding_counts':d['finding_counts'],'fixed_finding_counts':fc,'meta':d['meta']}
 return out
def agg(rows,names):
 sel=[rows[n]['counts'] for n in names]
 return {k:sum(c[k] for c in sel) for k in ['total','detected','function_flagged','missed']}
def compute(repo):
 root=repo/BASE;problems=[]
 contam=[]
 if ec.bundle_entry_gate(root,'bundle',contam):
  raise ValueError('bundle contamination — never read: '+'; '.join(contam[:3]))
 plp=ec.pinlist_read_closure(root)
 if plp:raise ValueError('pinlist unreadable fail-closed: '+'; '.join(plp))
 pin=strict(root/'PINNED_SOURCE.json')
 pin_paths=[x['path'] for x in pin['files']]
 if len(pin_paths)!=len(set(pin_paths)):problems.append('duplicate pinned source path')
 for x in pin['files']:
  erp=ec.pin_read_problems(root,x['path'])
  if erp:problems.extend(erp);continue
  p=root/x['path'];b=p.read_bytes() if p.is_file() else b''
  if not p.is_file():problems.append('missing '+x['path'])
  elif hashlib.sha256(b).hexdigest()!=x['sha256'] or len(b)!=x['byte_count']:problems.append('digest drift '+x['path'])
 doc=(root/'producer-docs/2026-12-06-lane-c-llm-remeasurement.md').read_text()
 pinrows,pprob=digest_pin_status(root,doc);problems.extend(pprob)
 rows=coverage_rows(root);brows,btotal=baseline_rows(repo)
 measured=[n for n in BASELINE_COHORT if n in rows and rows[n]['generated_at'].startswith('2026-12-06')]
 not_measured=[n for n in BASELINE_COHORT if n not in measured]
 fresh=[n for n,r in rows.items() if r['generated_at'].startswith('2026-12-06')]
 cur=agg(rows,measured);base={k:sum(brows[n][k] for n in measured) for k in ['total','detected','function_flagged','missed']}
 allfresh=agg(rows,fresh)
 composition={k:sum(rows[n]['finding_counts'][k] for n in measured) for k in ['total','defect_evidence','real','false_positive','unreviewed']}
 fixed_comp={k:sum(rows[n]['fixed_finding_counts'][k] for n in measured) for k in ['total','defect_evidence','real','false_positive','unreviewed']}
 fixed_alarm=sum(rows[n]['fixed_false_alarms'] for n in measured)
 table_section=doc.split('| specimen | counted attempts | successful attempt | notes |',1)[1].split('Attempt counts are',1)[0]
 table=[x for x in re.findall(r'^\| ([a-z0-9-]+) \| ([^|]+) \| ([^|]+) \|([^|]*)\|$',table_section,re.MULTILINE) if x[0]!='---']
 retry_not=[x[0] for x in table if 'not_measured' in x[3]]
 retry_complete=sorted(x[0] for x in table)==sorted(set(BASELINE_COHORT)|{'py-05-intutils','py-06-payment-posting','py-07-seq-posting','py-08-payout-split','ts-04-invoice-discount'})
 selection_disclosure='there is no selection among multiple successful runs' in doc and 'exactly one data set per specimen' in doc
 diff=strict(root/'consumer-inputs/specimen-non-audit-diff.json')
 olddef=strict(root/'consumer-inputs/rs01-DEFECTS-baseline-reference.json');newdef=strict(root/'consumer-inputs/rs01-DEFECTS-merge.json')
 catalog_count_same=len(olddef['defects'])==len(newdef['defects'])
 internal_completion_line='of 21 specimens, 19\ncompleted at least once' in doc and '2 never completed' in doc
 correction_log='Correction log' in doc and 'correct symmetric baseline is\n6/117' in doc
 analysis={
  'symmetric_values_present':all(x in doc for x in ['6/117 (5.1%)','25/117 (21.4%)','roughly 4×']),
  'asymmetric_demoted':'different population composition' in doc and 'clearly labeled secondary information' in doc,
  'false_alarm_caveat_present':'not comparable as a bare total' in doc and 'post-adjudication' in doc and 'unreviewed' in doc,
  'internal_completion_line_consistent':not internal_completion_line,
  'correction_log_present':correction_log,
 }
 result={
  'schema':S,
  'source':{'producer_commit':pin['producer_commit'],'baseline_reference_commit':pin['baseline_reference_commit'],'digest_pins_documented':len(pinrows),'digest_pins_matching':sum(x['match'] for x in pinrows)},
  'corpus':{'specimens':len(rows),'defects':sum(r['counts']['total'] for r in rows.values()),'baseline_cohort_specimens':len(BASELINE_COHORT),'baseline_cohort_defects':171,'postbaseline_specimens':sorted(set(rows)-set(BASELINE_COHORT))},
  'measurement_completion':{'fresh_coverage_rows':len(fresh),'baseline_measured':sorted(measured),'baseline_not_measured':sorted(not_measured),'expected_not_measured_match':sorted(not_measured)==sorted(NOT_MEASURED),'stale_not_measured_generated_at':{n:rows[n]['generated_at'] for n in not_measured}},
  'detection':{
   'current_symmetric':cur|{'rate':cur['detected']/cur['total']},
   'baseline_symmetric':base|{'rate':base['detected']/base['total']},
   'baseline_whole_cohort':{'detected':btotal,'total':171,'rate':btotal/171},
   'fresh_measured_including_postbaseline':allfresh|{'rate':allfresh['detected']/allfresh['total']},
   'ratio_symmetric':(cur['detected']/cur['total'])/(base['detected']/base['total']),
  },
  'retry_accounting':{'specimen_rows':len(table),'all_21_specimens_disclosed':retry_complete,'not_measured_rows':sorted(retry_not),'not_measured_rows_match':sorted(retry_not)==sorted(NOT_MEASURED),'selection_rule_disclosed':selection_disclosure,'independent_verifiability':'not_established: runner retry/invocation logs are not vendored; attempt counts remain producer-declared'},
  'false_alarms':{'current_fixed_raw_unreviewed_conservative':fixed_alarm,'current_fixed_finding_composition':fixed_comp,'current_finding_composition':composition,'baseline_post_adjudication':211,'bare_comparison_valid':False,'not_bare_comparable_justified':fixed_comp['unreviewed']==fixed_alarm and fixed_comp['unreviewed']>0},
  'measurement_integrity':{'baseline_cohort_non_generated_changes':diff['baseline_cohort_changes'],'rs01_defect_count_unchanged':catalog_count_same,'planted_catalog_unchanged_since_baseline':len(diff['baseline_cohort_changes'])==0,'correction_history_visible':correction_log},
  'analysis_doc':analysis,
  'boundary':'independent aggregation, byte/digest consistency, and disclosure completeness only; never measurement truth, implementation correctness, audit adequacy, statistical significance, approval, semantic equivalence, lane reliability, productivity, or outcome-quality evidence'
 }
 return problems,result
def validate(repo,p):
 try:d=strict(p)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if d!=e:pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.lane-c-llm-remeasurement-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'digest_pins':[e['source']['digest_pins_documented'],e['source']['digest_pins_matching']],'current_symmetric':[e['detection']['current_symmetric']['detected'],e['detection']['current_symmetric']['total']],'baseline_symmetric':[e['detection']['baseline_symmetric']['detected'],e['detection']['baseline_symmetric']['total']],'not_measured':len(e['measurement_completion']['baseline_not_measured']),'false_alarm_raw':e['false_alarms']['current_fixed_raw_unreviewed_conservative'],'completion_line_consistent':e['analysis_doc']['internal_completion_line_consistent'],'baseline_catalog_unchanged':e['measurement_integrity']['planted_catalog_unchanged_since_baseline']},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
