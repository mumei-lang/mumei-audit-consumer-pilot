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
S='mumei-audit-consumer-pilot.lane-c-round2-recheck/v0';R=Path('evidence/lane-c-round2-recheck/producer')
def strict(p):
 def hook(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=hook)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def blobsha(p):
 b=p.read_bytes();return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def specimen_name(path):return str(path).split('/specimens/',1)[1].rsplit('/coverage.json',1)[0]
def counts(rows,names):
 return {k:sum(rows[n]['counts'][k] for n in names) for k in ['total','detected','function_flagged','missed']}
def detected_ids(rows,n):return sorted(d['id'] for d in rows[n]['defects'] if d.get('status')=='detected')
def compute(repo):
 root=repo/R;problems=[]
 # hard-stop ordering: contamination anywhere in the evidence tree means zero
 # bytes read — the gate must run before the initial core artifact reads, not
 # just inside the pinlist verification below
 early_gate=[]
 if ec.bundle_entry_gate(repo/R.parent,'consumer pinlist tree',early_gate):
  raise ValueError('consumer pinlist tree contamination — zero bytes read: '+'; '.join(early_gate[:3]))
 summary=strict(root/'core/summary.json');run=strict(root/'core/run.json');report=(root/'core/2026-12-06-lane-c-round2-remeasurement.md').read_text()
 # root binding: the pinlist lives at the evidence tree root (R.parent) while
 # entries resolve against the producer/ subtree root — the gate root is the
 # whole tree so both the pinlist and the producer bytes are covered
 pinlist=ec.consumer_pinlist_verify(root,problems,gate_root=repo/R.parent,pinlist_path=repo/R.parent/'CONSUMER_PINLIST.sha256')
 # nested producer manifest closure: strict lexical + duplicate detection +
 # per-entry read closure/digest verification against the producer root
 man=ec.consumer_pinlist_verify(root,problems,pinlist_path=root/'core/MANIFEST.sha256',pinlist_name='MANIFEST.sha256',label='producer manifest',fileset=False,verify=False)
 # exact input bytes and round2 output bytes
 inputs={}
 for x in summary['inputs']:
  p=root/'coverage-inputs'/x['label']/(x['sha256']+'.json')
  ok=p.is_file() and sha(p)==x['sha256'] and len(p.read_bytes())==x['bytes'] and blobsha(p)==x['git_blob']
  if not ok:problems.append('input byte mismatch '+x['label']+' '+x['sha256'])
  inputs[(x['label'],x['path'])]=strict(p)
 r2={}
 for p in (root/'coverage-round2/specimens').glob('*/*/coverage.json'):
  rel=str(p.relative_to(root/'coverage-round2'));want=man.get('artifacts/'+rel)
  if not want or sha(p)!=want[0] or len(p.read_bytes())!=want[1]:problems.append('round2 coverage manifest mismatch '+rel)
  d=strict(p);r2[specimen_name(p)]=d
 # completion and invocation evidence
 spec_paths=run['protocol']['specimens'];names=[x.split('specimens/',1)[1] for x in spec_paths];inv=[]
 for sp,n in zip(spec_paths,names):
  ap=root/'invocations'/sp/'attempts.jsonl';lines=ap.read_text().splitlines()
  rows=[json.loads(x) for x in lines]
  ok=len(rows)==1 and rows[0].get('attempt')==1 and rows[0].get('outcome')=='success' and rows[0].get('exit_code')==0
  for stream in ['stdout','stderr']:
   f=root/'invocations'/sp/('attempt-01.'+stream);ok=ok and f.is_file() and sha(f)==rows[0][stream+'_sha256']
  if not ok:problems.append('invocation evidence mismatch '+n)
  inv.append({'specimen':n,'attempts':len(rows),'first_attempt_success':ok,'seconds':rows[0].get('seconds')})
 # cohorts
 A=[x.split('specimens/',1)[1] for x in summary['cohorts']['prior_not_measured_vs_baseline']['specimens']]
 B=[x.split('specimens/',1)[1] for x in summary['cohorts']['round2_vs_baseline_symmetric']['specimens']]
 C=sorted(set(B)-set(A));Cp=[x.split('specimens/',1)[1] for x in summary['cohorts']['round2_vs_round1_symmetric']['specimens']]
 # byte input rows keyed by exact specimen path: all coverage paths share suffix audit/with-llm/coverage.json
 def inp(label,n):return inputs[(label,'specimens/'+n+'/audit/with-llm/coverage.json')]
 def rowset(label,names):return {n:inp(label,n) for n in names}
 baseA=rowset('baseline',A);baseB=rowset('baseline',B);baseC=rowset('baseline',C);r1C=rowset('round1',C);r1Cp=rowset('round1',Cp)
 vals={}
 for key,rows,names in [('A_baseline',baseA,A),('A_round2',r2,A),('B_baseline',baseB,B),('B_round2',r2,B),('C_baseline',baseC,C),('C_round1',r1C,C),('C_round2',r2,C),('Cp_round1',r1Cp,Cp),('Cp_round2',r2,Cp),('D_round2',r2,names)]:vals[key]=counts(rows,names)
 exact_same={n:detected_ids(r1C,n)==detected_ids(r2,n) for n in C}
 # independent manifest pins for report-documented evidence files
 manifest_entries=len(man)
 def vendored_manifest_path(x):
  if x.startswith('artifacts/'):return root/'coverage-round2'/x[len('artifacts/'):]
  return root/x
 selected=[x for x in man if Path(x).suffix in {'.jsonl','.stdout','.stderr'} or x.endswith('coverage.json')]
 manifest_bytes_ok=bool(selected) and all((lambda p:p.is_file() and sha(p)==man[x][0] and len(p.read_bytes())==man[x][1])(vendored_manifest_path(x)) for x in selected)
 if not manifest_bytes_ok:problems.append('vendored manifest byte subset mismatch')
 pins={k:{'llm_model':run['pins']['llm_model'],'mumei_agent_commit':run['pins']['mumei_agent_commit'],'mumei_commit':run['pins']['mumei_commit'],'openai_api_key_set':run['pins']['openai_api_key_set']} for k in ['run']}
 expected={'A_baseline':[6,54],'A_round2':[20,54],'B_baseline':[12,171],'B_round2':[45,171],'C_baseline':[6,117],'C_round1':[25,117],'C_round2':[25,117],'Cp_round1':[25,122],'Cp_round2':[25,122],'D_round2':[45,176]}
 value_match={k:[vals[k]['detected'],vals[k]['total']]==v for k,v in expected.items()}
 report_checks={'headline_values':all(x in report for x in ['20/54 (37.0%)','45/171 (26.3%)','25/117 (21.4%)','45/176 (25.6%)']),'cohort_c_prime_disclosed':'C\'. as C plus the five single-defect specimens' in report,'sampling_variance_caveat':'single runs at the\n  provider\'s default temperature' in report or 'single runs' in report,'false_alarm_caveat':'raw' in report and ('not comparable' in report or 'not compared' in report),'merge_digest_pinned':'1186e8df7ad94cd0fea7f0d2c2b5bf1fcbdccc92ac7bb1a9c5965734cbefafce' in report,'secrets_absent':'sk-or-' not in report and 'OPENAI_API_KEY' not in report}
 return problems,{'schema':S,'source':{'producer_commit':run['pins']['mumei_demo_commit'],'mumei_agent_commit':run['pins']['mumei_agent_commit'],'evidence_inputs':len(summary['inputs']),'manifest_entries':manifest_entries,'manifest_bytes_verified_subset':manifest_bytes_ok},'completion':{'specimens':len(names),'all_first_attempt_success':all(x['first_attempt_success'] for x in inv),'attempts_total':sum(x['attempts'] for x in inv),'invocations':inv,'run_window_utc':[run['started_at'],run['ended_at']]},'cohorts':{k:vals[k]|{'rate':vals[k]['detected']/vals[k]['total'],'matches_reported_value':value_match[k]} for k in expected},'round1_round2_exact_detected_ids':{'cohort_C_all_exact':all(exact_same.values()),'per_specimen':exact_same},'analysis_doc':report_checks,'boundary':'independent byte pinning, completion accounting, cohort aggregation and disclosure checks only; never measurement truth, implementation correctness, audit adequacy, statistical significance, approval, semantic equivalence, lane reliability, productivity, or outcome-quality evidence'}
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if d!=e:pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.lane-c-round2-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'specimens':e['completion']['specimens'],'attempts_total':e['completion']['attempts_total'],'B_round2':[e['cohorts']['B_round2']['detected'],e['cohorts']['B_round2']['total']],'B_baseline':[e['cohorts']['B_baseline']['detected'],e['cohorts']['B_baseline']['total']],'A_round2':[e['cohorts']['A_round2']['detected'],e['cohorts']['A_round2']['total']],'exact_ids_cohort_C':e['round1_round2_exact_detected_ids']['cohort_C_all_exact']},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
