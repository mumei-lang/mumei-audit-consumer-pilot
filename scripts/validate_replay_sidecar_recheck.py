#!/usr/bin/env python3
import argparse,hashlib,json,glob
from pathlib import Path
S='mumei-audit-consumer-pilot.replay-sidecar-recheck/v0';R=Path('evidence/replay-sidecar-recheck')
def js(p):
 def h(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=h)
def scan(root):
 p=[];base=root/R;pin=js(base/'PINNED_SOURCE.json');exp={x['path']:x for x in pin['files']};act={str(x.relative_to(base)):x for d in ('producer-docs','manifests') for x in (base/d).rglob('*') if x.is_file()}
 for x in sorted(set(exp)^set(act)):p.append('pin coverage mismatch '+x)
 for x in sorted(set(exp)&set(act)):
  b=act[x].read_bytes()
  if exp[x]['sha256']!=hashlib.sha256(b).hexdigest() or exp[x]['byte_count']!=len(b):p.append('pin digest mismatch '+x)
 rounds={}
 for n,pc,rc,rep,div in [(4,41,34,31,3),(5,41,31,28,3),(6,75,31,25,6)]:
  name=f'round{n}';m=js(base/'manifests'/f'{name}.json');rows=[]
  for f in glob.glob(str(root/f'evidence/iteration2-real-bundles/{name}/report*.json')):rows+=js(Path(f))['rows']
  keys={f"{x['cohort_key']['id']}/run{x['cohort_key']['run']}" for x in rows};ports=set(m['ports'])
  ts3=[x for x in rows if x['cohort_key']['id']=='TS03-D09'];ts1=[x for x in rows if x['cohort_key']['id']=='TS01-D07' and x['cohort_key']['run']==2]
  rounds[name]={'measured_rows':m['measured_rows'],'port_count':len(ports),'port_count_expected':pc,'report_row_count':len(rows),'report_row_count_expected':rc,'report_rows_subset_of_ports':keys<=ports,'report_row_keys_unique':len(keys)==len(rows),'z3_libz3_sha256':m['z3_runtime']['files']['libz3.so']['sha256'],'z3_pin_matches':all(f.get('sha256')=='a39c876972b15a059ebe005885e7cc419951cf17ce41a615585ce097cc2c1aa4' and f.get('bytes')==34519280 for f in m['z3_runtime']['files'].values()) and m['z3_runtime']['files']['libz3.so']['sha256']=='a39c876972b15a059ebe005885e7cc419951cf17ce41a615585ce097cc2c1aa4','executor_pin_matches':m['executor']['sha256']=='b2bc9b01808087994dac7b1642237d6a32d21aa291e4bfaabb4ce01c9f5bfe7f','ts03_d09_recorded_false_acceptance_count':sum(x['baseline_label_reference']['buggy_outcome']=='proven' and x['baseline_label_reference']['is_false_acceptance'] for x in ts3),'ts01_d07_run2_recorded':ts1[0]['baseline_label_reference'] if ts1 else None,'producer_claimed_replay':{'rows_replayed':rc,'reproduced':rep,'diverged':div,'not_established':0},'replay_outcome_counts_independently_verifiable':False,'replay_outcome_counts_not_verifiable_reason':'machine-readable reconstruction reports are not committed in the producer repository or vendored evidence; narrative counts cannot be byte-verified'}
  if len(ports)!=pc or len(rows)!=rc or not keys<=ports or len(keys)!=len(rows) or not rounds[name]['z3_pin_matches'] or not rounds[name]['executor_pin_matches']:p.append(name+' structural mismatch')
 assessment={'reconstruction_reports_committed':False,'replay_outcome_counts_independently_verifiable':False,'ts03_d09_false_acceptance_labels_supported':all(rounds[f'round{n}']['ts03_d09_recorded_false_acceptance_count']==(5 if n==6 else 3) for n in (4,5,6)),'ts01_d07_run2_false_acceptance_claim_supported':False,'ts01_d07_run2_consumer_observation':rounds['round6']['ts01_d07_run2_recorded'],'producer_escalation_required':True,'boundary':'structural evidence-chain consistency only; replay outcome narratives remain unverified where machine-readable reports are absent; never correctness, adequacy, defect-detection quality, approval, semantic equivalence, or outcome-quality evidence'}
 return {'schema':S,'surface':'replay sidecar reconstruction evidence','rounds':rounds,'producer_claim_assessment':assessment},p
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
