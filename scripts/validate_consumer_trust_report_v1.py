#!/usr/bin/env python3
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from build_consumer_trust_report_v1 import build
from build_consumer_trust_report import strict
S='mumei-audit-consumer-pilot.consumer-trust-report/v1';ROOT={'schema','target_scope','source_matrix','independent_recomputation','producer_declaration','not_established','links_not_established','assumed_correspondence_policy','inventory','boundary','links_not_established_final_state','final_state_evidence','final_state_inventory'};FS={'link_id','join_id','link_class','resolution_state','counts_as_current_gap','supporting_evidence','residual_boundary','remaining_required_evidence'};PIN={'path','sha256','byte_count'};INV={'original_links_not_established','resolved_at_posthoc_chain_linkage_level','resolved_at_behavioral_replay_level','narrowed_but_gap_remains','insufficient_support_gap_remains','current_gap_count','fully_closed_without_residual_boundary'}
def validate(repo,p):
 pr=[]
 try:d=strict(p)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 if set(d)!=ROOT:pr.append('exact root keys violation')
 if d.get('schema')!=S:pr.append('schema mismatch')
 try:e=build(repo)
 except Exception as x:return {'outcome':'not_established','problems':['trust v1 inputs unreadable '+type(x).__name__]}
 if json.dumps(d,sort_keys=True,separators=(',',':'))!=json.dumps(e,sort_keys=True,separators=(',',':')):pr.append('independent recomputation mismatch')
 for i,x in enumerate(d.get('links_not_established_final_state',[]) if isinstance(d.get('links_not_established_final_state'),list) else []):
  if not isinstance(x,dict) or set(x)!=FS:pr.append(f'final_state[{i}] exact keys violation')
  elif x['counts_as_current_gap'] not in (True,False):pr.append(f'final_state[{i}] invalid gap boolean')
 for k,x in (d.get('final_state_evidence') or {}).items():
  if not isinstance(x,dict) or set(x)!=PIN:pr.append('final evidence pin exact keys violation '+str(k))
 inv=d.get('final_state_inventory')
 if not isinstance(inv,dict) or set(inv)!=INV:pr.append('final state inventory exact keys violation')
 else:
  xs=d.get('links_not_established_final_state',[]) if isinstance(d.get('links_not_established_final_state'),list) else []
  if inv.get('original_links_not_established')!=len(xs) or inv.get('current_gap_count')!=sum(1 for x in xs if isinstance(x,dict) and x.get('counts_as_current_gap') is True) or inv.get('fully_closed_without_residual_boundary')!=0:pr.append('final state inventory internal mismatch')
 if 'not original capture' not in d.get('boundary','') or 'never correctness' not in d.get('boundary',''):pr.append('boundary insufficient')
 return {'schema':'mumei-audit-consumer-pilot.consumer-trust-report-v1-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':e['final_state_inventory'],'boundary':'trust report structural validation only; never correctness or outcome-quality evidence'}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();r=validate(a.repo,a.artifact);print(json.dumps(r,sort_keys=True));return 1 if r['problems'] else 0
if __name__=='__main__':raise SystemExit(main())
