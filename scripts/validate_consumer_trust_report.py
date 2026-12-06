#!/usr/bin/env python3
import argparse,hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from build_consumer_trust_report import build,strict
S='mumei-audit-consumer-pilot.consumer-trust-report/v0';ROOT={'schema','target_scope','source_matrix','independent_recomputation','producer_declaration','not_established','links_not_established','assumed_correspondence_policy','inventory','boundary'};ER={'join_id','edge_id','edge_kind','taxonomy','establishment','from_artifact','to_artifact','subject','evidence','consumer_opt_in'};LR={'link_id','join_id','artifact_pair','subject','reason','required_evidence','blocking'};PIN={'path','sha256','byte_count'};POL={'accepted_without_consumer_opt_in','assumed_edges_in_scope'};INV={'join_count','independent_recomputation','producer_declaration','not_established','links_not_established'}
def validate(repo,p):
 pr=[]
 try:d=strict(p)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 if set(d)!=ROOT:pr.append('exact root keys violation')
 if d.get('schema')!=S:pr.append('schema mismatch')
 if d.get('target_scope')!='rounds 4-7 and machine-tv evidence joins':pr.append('target scope mismatch')
 sm=d.get('source_matrix')
 if not isinstance(sm,dict) or set(sm)!=PIN:pr.append('source matrix pin exact keys violation')
 try:expected=build(repo)
 except Exception as e:return {'outcome':'not_established','problems':[f'underlying trust inputs unreadable: {type(e).__name__}']}
 if d.get('source_matrix')!=expected['source_matrix']:pr.append('source matrix pin mismatch')
 for key,shape in [('independent_recomputation',ER),('producer_declaration',ER),('not_established',ER)]:
  xs=d.get(key)
  if not isinstance(xs,list):pr.append(f'{key} not list');continue
  for i,x in enumerate(xs):
   if not isinstance(x,dict) or set(x)!=shape:pr.append(f'{key}[{i}] exact keys violation')
  if xs!=expected[key]:pr.append(f'{key} recomputation mismatch')
 xs=d.get('links_not_established')
 if not isinstance(xs,list):pr.append('links_not_established not list');xs=[]
 for i,x in enumerate(xs):
  if not isinstance(x,dict) or set(x)!=LR:pr.append(f'links_not_established[{i}] exact keys violation')
 if xs!=expected['links_not_established']:pr.append('links_not_established recomputation mismatch')
 pol=d.get('assumed_correspondence_policy')
 if not isinstance(pol,dict) or set(pol)!=POL:pr.append('assumed policy exact keys violation')
 elif pol!=expected['assumed_correspondence_policy']:pr.append('assumed policy recomputation mismatch')
 if isinstance(pol,dict) and pol.get('accepted_without_consumer_opt_in') is not False:pr.append('assumed correspondence accepted without consumer opt-in')
 for x in d.get('independent_recomputation',[]) if isinstance(d.get('independent_recomputation'),list) else []:
  if x.get('taxonomy') in {'semantic_equality','translation_validation'}:pr.append('independent recomputation semantic/translation taxonomy leakage')
 inv=d.get('inventory')
 if not isinstance(inv,dict) or set(inv)!=INV:pr.append('inventory exact keys violation')
 elif inv!=expected['inventory']:pr.append('inventory recomputation mismatch')
 if 'never correctness' not in d.get('boundary','') or 'semantic equivalence' not in d.get('boundary',''):pr.append('boundary insufficient')
 return {'schema':'mumei-audit-consumer-pilot.consumer-trust-report-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':expected['inventory'],'boundary':'trust report structural validation only; never correctness or outcome-quality evidence'}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
