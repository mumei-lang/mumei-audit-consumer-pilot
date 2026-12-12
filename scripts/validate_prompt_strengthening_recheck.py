#!/usr/bin/env python3
import argparse
import hashlib
import json
import random
from pathlib import Path

try:
 import evidence_containment as ec
except ImportError:
 import sys as _sysc
 _sysc.path.insert(0,str(Path(__file__).resolve().parent))
 import evidence_containment as ec
S='mumei-audit-consumer-pilot.prompt-strengthening-recheck/v0';R=Path('evidence/prompt-strengthening-recheck/producer')
def strict(p):
 def hook(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=hook)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def counts(x):
 run=x['runs'][0];return {'cases':len(run),'false_acceptance':sum(r['buggy']['outcome']=='proven' for r in run),'evidence_surviving_false_acceptance':sum(r['buggy']['outcome']=='proven' and not r.get('domain_evidence') for r in run),'both_right':sum(r['buggy']['outcome']=='refuted' and r['fixed']['outcome']=='proven' for r in run),'false_acceptance_ids':sorted(r['id'] for r in run if r['buggy']['outcome']=='proven')}
def boot(diffs):
 r=random.Random(0);xs=[]
 for _ in range(10000):xs.append(sum(r.choice(diffs) for _ in diffs)/len(diffs))
 xs.sort();return [xs[249],xs[9749]]
def series(root,kind):
 out={}
 for arm in 'AB':
  rows=[]
  for i in range(1,6):rows.append(counts(strict(root/kind/f'round{i}-arm{arm}.json')))
  out[arm]={'rounds':rows,'false_acceptance':[x['false_acceptance'] for x in rows],'evidence_surviving_false_acceptance':[x['evidence_surviving_false_acceptance'] for x in rows],'both_right':[x['both_right'] for x in rows]}
 diff=[a-b for a,b in zip(out['A']['false_acceptance'],out['B']['false_acceptance'])]
 out['paired']={'differences':diff,'mean':sum(diff)/len(diff),'bootstrap_percentile_interval_python_random_seed0':boot(diff),'both_right_mean_regression':sum(out['A']['both_right'])/5-sum(out['B']['both_right'])/5}
 return out
def compute(repo):
 root=repo/R;problems=[]
 # root binding: pinlist lives at the evidence tree root (R.parent) while
 # entries resolve against the producer/ subtree root — gate_root widened to
 # the whole tree so both the pinlist and the producer bytes are covered;
 # legacy silently overwrote duplicate entries — helper detection is an
 # intentional strengthening, valid evidence has no duplicates.
 # NOTE: this tree is itself the cross-tree source for fa-correction — that
 # direction is closed on the fa-correction consumer side (merged in R2b).
 # The tree root itself is exactly closed: only the pinlist file and the
 # producer/ directory may exist at the top level — a stray regular entry
 # directly under the tree root is a fail-closed problem (the producer
 # subtree fileset closure cannot see it).
 ec.consumer_pinlist_verify(root,problems,gate_root=repo/R.parent,pinlist_path=repo/R.parent/'CONSUMER_PINLIST.sha256',shape=({'CONSUMER_PINLIST.sha256'},{'producer'}))
 pins={
 'single/baseline-2026-12-06-three-runs.json':'4a1ab7f39ea0e8632dc61d8da00d24af6eb6296dca34f6be2d1b8654355fbd50',
 'single/canonical-final-config.json':'1321682b1d80bda23b58b4efefe302c9af5425289716ac093700d5008de67e3d',
 'single/run1-transient-v3-config.json':'64a6d4b31c7cb49d2dc847fc94c8ceeb1b9f8d36ba90d8622270bff2f5daf96a'}
 report=(root/'docs/2026-12-06-multiround-prompt-comparison.md').read_text()
 import re
 for rel,want in re.findall(r'\| (round\d-arm[AB]) \| `([0-9a-f]{64})` \|',report):
  kind='multiround-replication' if len(pins)<13 else 'multiround';pins[kind+'/'+rel+'.json']=want
 # first table and second table are interleaved in document order; correct explicitly by actual digest groups
 pins={}
 for rel,want in [('baseline','4a1ab7f39ea0e8632dc61d8da00d24af6eb6296dca34f6be2d1b8654355fbd50'),('canonical','1321682b1d80bda23b58b4efefe302c9af5425289716ac093700d5008de67e3d'),('transient','64a6d4b31c7cb49d2dc847fc94c8ceeb1b9f8d36ba90d8622270bff2f5daf96a')]:pins['single/'+{'baseline':'baseline-2026-12-06-three-runs','canonical':'canonical-final-config','transient':'run1-transient-v3-config'}[rel]+'.json']=want
 rep_exp={'round1-armA':'6444353c8cf504c97fd88a1fb5d41243e11218ab601eb1adf87ae9ddf02b0cd5','round1-armB':'0c06bbdb0fb7c158fb1e9465ea66327d9b0ad0a76b0f5f63b46f134e058663b1','round2-armA':'178b22e5c095edc750e476cbc268a5a29f5fdbf135ebb87e602222074b44adbd','round2-armB':'85e553e87bea487891ddeca7e73757dac06bb857bb24624827044d253f565c4c','round3-armA':'b49492c15f06f1661a6f252a71079087b8599a05f5233106a068ebfbd53933a1','round3-armB':'376d292c523b4ad7287ba35f8473f4016ca4e1d21e4caeec1c4397baf2b77568','round4-armA':'792eec5f68031bdd5aa4a5e88047f8ece2495ae25a8d92563d1c4472ec8d7a9c','round4-armB':'8b1846041b3c21c12cb1d6dd832e6b240abd293e4c804fc39e0d9eeb9359708d','round5-armA':'3f1a83a75d4e894c53682e21359659b980feb9530e94dc1e6d06be11f1c002cd','round5-armB':'8e2939f6a137275cf1e9990e702518044fa0c8ff72c982fda1315a3b2e7de099'}
 first_exp={'round1-armA':'1b19f2b3fe6200f8ae691f6bb629164df93c9d54772ad99fd6e63a9b54d5a385','round1-armB':'4726c871ebdecdc2fe7a8c7bcbb59817a86fa83b396187882584125b58f3bdb6','round2-armA':'74fe08100f52069318348054ec80dead083f185842f8ba68a0fe81baf6d9db5d','round2-armB':'72e1047f885403b5a39eab73e773804b7ea9829034fe6bdf803f7609403b0ae9','round3-armA':'4693fecaa25cb451e8a6cf9719fba481b6f688d4af74c159e52f6207b1f495a3','round3-armB':'07dbe8effb18e19b7cf69b84a89cf864fe441758c4469c7c20e9a5ad90d5a4d4','round4-armA':'91ecc4ac3f3bbd05a1a2849a77beeddea51a7a9742cece33a8f2f9ac90f27b82','round4-armB':'92a228022c2e5e0c490eff0908b3bc14f3f242015b0ea6da8cfb8fd9a475f62f','round5-armA':'1fbcbe831aafde015b8c1f6dba3327f9770160df2bdc3dd51e95046557827461','round5-armB':'3960ff2dc9cca62d19f8c35020d181b1d26599b019122ee568665d7adabbdd3e'}
 for k,v in rep_exp.items():pins['multiround-replication/'+k+'.json']=v
 for k,v in first_exp.items():pins['multiround/'+k+'.json']=v
 actual={}
 for rel,want in pins.items():
  p=root/rel;got=sha(p) if p.is_file() else None;actual[rel]={'sha256':got,'expected_sha256':want,'match':got==want}
  if got!=want:problems.append('digest pin mismatch '+rel)
 base=strict(root/'single/baseline-2026-12-06-three-runs.json');canon=strict(root/'single/canonical-final-config.json');trans=strict(root/'single/run1-transient-v3-config.json')
 bruns=[]
 for run in base['runs']:
  bruns.append({'cases':len(run),'false_acceptance':sum(r['buggy']['outcome']=='proven' for r in run),'both_right':sum(r['buggy']['outcome']=='refuted' and r['fixed']['outcome']=='proven' for r in run),'false_acceptance_ids':sorted(r['id'] for r in run if r['buggy']['outcome']=='proven'),'domain_evidence_fields_present':any('domain_evidence' in r for r in run)})
 base_ids=set().union(*(set(x['false_acceptance_ids']) for x in bruns));cc=counts(canon);tc=counts(trans)
 def row(x,id):return next(r for r in x['runs'][0] if r['id']==id)
 single={'baseline_runs':bruns,'canonical':cc,'transient_first_run':tc,'expected_primary_values_match':[x['false_acceptance'] for x in bruns]==[4,4,3] and cc['false_acceptance']==4 and tc['false_acceptance']==2,'both_right_values_match':[x['both_right'] for x in bruns]==[54,55,49] and cc['both_right']==51 and tc['both_right']==53,'no_new_false_acceptance_ids':set(cc['false_acceptance_ids'])<=base_ids and set(tc['false_acceptance_ids'])<=base_ids,'ts03_d09_full_percent_contract':'percent >= 0' in row(canon,'TS03-D09')['contract']['requires'] and 'percent <= 100' in row(canon,'TS03-D09')['contract']['requires'],'sol03_d02_requires_true':row(canon,'SOL03-D02')['contract']['requires']=='true','baseline_evidence_surviving_independently_verifiable':all(x['domain_evidence_fields_present'] for x in bruns)}
 replication=series(root,'multiround-replication');first=series(root,'multiround')
 rep_expect={'A_false_acceptance':[2,4,5,4,4],'B_false_acceptance':[1,1,3,2,3],'paired_differences':[1,3,2,2,1],'paired_mean':1.8,'interval':[1.2,2.4],'guardrail_regression':2.6}
 first_expect={'A_false_acceptance':[2,4,3,4,3],'B_false_acceptance':[2,0,2,3,2],'paired_differences':[0,4,1,1,1],'paired_mean':1.4,'interval':[0.4,2.8],'guardrail_regression':1.4}
 consistency={'replication':{'A_false_acceptance':replication['A']['false_acceptance']==rep_expect['A_false_acceptance'],'B_false_acceptance':replication['B']['false_acceptance']==rep_expect['B_false_acceptance'],'paired_differences':replication['paired']['differences']==rep_expect['paired_differences'],'paired_mean':replication['paired']['mean']==rep_expect['paired_mean'],'bootstrap_interval':replication['paired']['bootstrap_percentile_interval_python_random_seed0']==rep_expect['interval'],'guardrail_regression':round(replication['paired']['both_right_mean_regression'],1)==rep_expect['guardrail_regression']},'first_run':{'A_false_acceptance':first['A']['false_acceptance']==first_expect['A_false_acceptance'],'B_false_acceptance':first['B']['false_acceptance']==first_expect['B_false_acceptance'],'paired_differences':first['paired']['differences']==first_expect['paired_differences'],'paired_mean':first['paired']['mean']==first_expect['paired_mean'],'bootstrap_interval':first['paired']['bootstrap_percentile_interval_python_random_seed0']==first_expect['interval'],'guardrail_regression':round(first['paired']['both_right_mean_regression'],1)==first_expect['guardrail_regression']}}
 return problems,{'schema':S,'digest_pins':{'total':len(pins),'matching':sum(x['match'] for x in actual.values()),'entries':actual},'single_round':single,'multiround_replication':replication,'multiround_first_run':first,'producer_report_consistency':consistency,'notable_inconsistencies':{'first_run_round1_armB_false_acceptance':'producer report says 2/71; pinned bytes independently count 3/71 (PY03-D05, SOL03-D02, TS03-D09)','baseline_evidence_surviving_false_acceptance':'not independently byte-verifiable because pinned baseline runs lack domain_evidence fields'},'boundary':'independent byte pinning, benchmark row aggregation, negative-control comparison and report consistency checks only; never measurement truth, implementation correctness, semantic equivalence, causal adequacy, approval, productivity, or outcome-quality evidence'}
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if d!=e:pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.prompt-strengthening-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'digest_pins':[e['digest_pins']['matching'],e['digest_pins']['total']],'single_primary_match':e['single_round']['expected_primary_values_match'],'replication_B_values_match':e['producer_report_consistency']['replication']['B_false_acceptance'],'first_run_B_values_match':e['producer_report_consistency']['first_run']['B_false_acceptance'],'inconsistencies':len(e['notable_inconsistencies'])},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
