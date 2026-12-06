#!/usr/bin/env python3
import argparse,hashlib,json
from pathlib import Path
S='mumei-audit-consumer-pilot.lane-c-round3-void-recheck/v0';R=Path('evidence/lane-c-round3-void-recheck');P=R/'producer'
def strict(p):
 def hook(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=hook)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def exact(a,b):
 if type(a) is not type(b):return False
 if isinstance(a,dict):return a.keys()==b.keys() and all(exact(a[k],b[k]) for k in a)
 if isinstance(a,list):return len(a)==len(b) and all(exact(x,y) for x,y in zip(a,b))
 return a==b
def compute(repo):
 root=repo/R;prod=root/'producer';problems=[];pin={}
 for line in (root/'CONSUMER_PINLIST.sha256').read_text().splitlines():
  h,b,rel=line.split(maxsplit=2)
  if rel in pin:problems.append('duplicate consumer pinlist entry '+rel)
  pin[rel]=(h,int(b))
 actual={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p.name!='CONSUMER_PINLIST.sha256'}
 if set(pin)!=actual:problems.append('consumer pinlist file set mismatch')
 for rel,(h,b) in pin.items():
  p=root/rel
  if not p.is_file() or sha(p)!=h or len(p.read_bytes())!=b:problems.append('consumer pinlist mismatch '+rel)
 man=prod/'MANIFEST.sha256';manifest={}
 for line in man.read_text().splitlines():
  h,b,rel=line.split(maxsplit=2);manifest[rel]=(h,int(b))
 mactual={str(p.relative_to(prod)) for p in prod.rglob('*') if p.is_file() and p.name!='MANIFEST.sha256'}
 if set(manifest)!=mactual:problems.append('producer manifest file set mismatch')
 for rel,(h,b) in manifest.items():
  p=prod/rel
  if sha(p)!=h or len(p.read_bytes())!=b:problems.append('producer manifest mismatch '+rel)
 run=strict(prod/'run.json');summary=strict(prod/'summary.json')
 table={}
 for spec in run['protocol']['specimens']:
  ap=prod/'artifacts'/spec/'audit.json';fp=prod/'artifacts'/spec/'fixed/audit.json'
  planted=strict(ap);fixed=strict(fp) if fp.is_file() else None
  pc=(planted.get('llm_usage') or {}).get('calls',0);fc=(fixed.get('llm_usage') or {}).get('calls',0) if fixed else None
  table[spec]={'planted_calls':pc,'fixed_calls':fc,'has_fixed':fixed is not None,'planted_status':planted.get('verification_status'),'planted_llm_usage_null':planted.get('llm_usage') is None}
 expected={'specimens/go/go-01-inventory-api':(9,6),'specimens/go/go-02-logscan-cli':(3,2),'specimens/go/go-03-auth-gateway':(6,6),'specimens/python/py-01-expense-tracker':(6,6),'specimens/python/py-02-report-cli':(5,4),'specimens/python/py-03-ledger-api':(3,0),'specimens/python/py-04-doc-vault':(3,0),'specimens/python/py-05-intutils':(0,None),'specimens/python/py-06-payment-posting':(0,None),'specimens/python/py-07-seq-posting':(0,None),'specimens/python/py-08-payout-split':(0,None),'specimens/rust/rs-01-bank-core':(0,0),'specimens/rust/rs-02-kv-server':(0,0),'specimens/rust/rs-03-matrix-tool':(0,0),'specimens/solidity/sol-01-token-vault':(0,0),'specimens/solidity/sol-02-auction':(0,0),'specimens/solidity/sol-03-staking-rewards':(0,0),'specimens/typescript/ts-01-task-board':(0,0),'specimens/typescript/ts-02-url-shortener':(0,0),'specimens/typescript/ts-03-invoice-cli':(0,0),'specimens/typescript/ts-04-invoice-discount':(0,None)}
 table_matches={s:(x['planted_calls'],x['fixed_calls'])==expected[s] for s,x in table.items()}
 if not all(table_matches.values()):problems.append('llm call table mismatch')
 all_reported=sum(1 for x in table.values() if x['planted_calls']>0 and x['fixed_calls'] is not None and x['fixed_calls']>0)
 no_llm=sum(1 for x in table.values() if x['planted_calls']==0 and (x['fixed_calls'] in (None,0)))
 doc=(root/'producer-report.md').read_text();pre=(root/'preregistration.md').read_text()
 patch=root/'demo-780.patch'
 result={'schema':S,'producer_patch':{'merge_commit':'f648b64b','sha256':sha(patch),'bytes':len(patch.read_bytes())},'evidence_integrity':{'producer_manifest_sha256':sha(man),'producer_manifest_bytes':len(man.read_bytes()),'producer_manifest_entries':len(manifest),'consumer_pinlist_entries':len(pin),'manifest_exact':not any('producer manifest' in x for x in problems)},'run':{'started_at':run['started_at'],'ended_at':run['ended_at'],'specimens':len(run['protocol']['specimens']),'llm_temperature':run['protocol']['llm_temperature'],'mumei_agent_commit':run['pins']['mumei_agent_commit'],'mumei_demo_commit':run['pins']['mumei_demo_commit'],'openai_api_key_set':run['pins']['openai_api_key_set']},'summary_raw_not_result':{'attempts_total':summary.get('attempts_total'),'status_counts':summary.get('status_counts')},'llm_call_table':table,'table_matches_documented_rows':table_matches,'derived_failure_shape':{'specimens_with_llm_calls_in_every_report':all_reported,'specimens_with_no_llm_call':no_llm,'expected_all_reported':5,'expected_no_llm':14},'void_decision_support':{'prereg_provider_wide_void_rule':'provider-wide failure' in pre or 'provider-wide' in pre,'report_declares_void':'The round is void' in doc,'counts_not_used':('None of its counts is reported or used' in doc or 'None of its\ncounts is reported or used' in doc),'not_resumed_or_rerun':'not resumed or\nre-run' in doc or 'not resumed or re-run' in doc,'selection_effect_disclosed':'selection effect' in doc,'silent_fallback_disclosed':'silent' in doc and 'deterministic path' in doc},'boundary':'independent byte/call-count recomputation and void-decision evidence consistency only; never Lane C measurement correctness, defect detection quality, implementation correctness, approval, productivity, or outcome-quality evidence'}
 required=['prereg_provider_wide_void_rule','report_declares_void','counts_not_used','not_resumed_or_rerun','selection_effect_disclosed','silent_fallback_disclosed']
 if all_reported!=5 or no_llm!=14 or not all(result['void_decision_support'][k] for k in required):problems.append('void decision support mismatch')
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.lane-c-round3-void-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'specimens':e['run']['specimens'],'llm_every_report':e['derived_failure_shape']['specimens_with_llm_calls_in_every_report'],'no_llm_call':e['derived_failure_shape']['specimens_with_no_llm_call'],'manifest_entries':e['evidence_integrity']['producer_manifest_entries']},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
