#!/usr/bin/env python3
"""Build consumer trust report v1 with final links_not_established state overlay."""
import argparse,hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from build_consumer_trust_report import build as build_v0
S='mumei-audit-consumer-pilot.consumer-trust-report/v1'
def pin(repo,path):
 b=(repo/path).read_bytes();return {'path':str(path),'sha256':hashlib.sha256(b).hexdigest(),'byte_count':len(b)}
def final_state(repo,v0):
 chain_pin=pin(repo,Path('metrics/execution-log-chain-recheck/v0.json'));replay_pin=pin(repo,Path('metrics/replay-sidecar-recheck/v0.json'));r7_pin=pin(repo,Path('metrics/round7-byte-import-recheck/v0.json'))
 out=[];resolved=open_gaps=0
 for link in v0['links_not_established']:
  pair=link.get('artifact_pair') or [];join=link.get('join_id','')
  if pair and pair[0]=='generation-evidence':
   support=['execution-log chain consumer re-check'] + (['round7 byte-import consumer re-check'] if join.startswith('round7-') else [])
   entry={'link_id':link['link_id'],'join_id':join,'link_class':'execution-log causal chain','resolution_state':'resolved_at_posthoc_chain_linkage_level','counts_as_current_gap':False,'supporting_evidence':support,'residual_boundary':'resolution is limited to normalized post-hoc chain-of-custody linkage; it is not original raw execution-log capture, and llm_request_id remains never captured/unrecoverable','remaining_required_evidence':['original capture fields that were never recorded, if a future policy requires original-capture provenance']}
   resolved+=1
  elif pair and pair[0]=='candidates-manifest':
   support=(['replay reconstruction reports consumer re-check'] if join in {'round4-real-v0','round5-real-v0','round6-real-v0'} else ['round7 byte-import consumer re-check'])
   entry={'link_id':link['link_id'],'join_id':join,'link_class':'exact-executor replay environment','resolution_state':'narrowed_but_gap_remains','counts_as_current_gap':True,'supporting_evidence':support,'residual_boundary':'replay counts or byte-complete inputs are independently narrowed where cited, but fresh exact-executor re-execution is still not established because complete sidecar bytes, executor bytes, and a digest-pinned invocation environment are absent','remaining_required_evidence':['complete replay sidecar bytes','executor bytes','digest-pinned invocation environment']}
   open_gaps+=1
  else:
   entry={'link_id':link['link_id'],'join_id':join,'link_class':'unclassified','resolution_state':'unclassified_gap','counts_as_current_gap':True,'supporting_evidence':[],'residual_boundary':'unclassified links never silently close','remaining_required_evidence':link.get('required_evidence',[])}
   open_gaps+=1
  out.append(entry)
 inv={'original_links_not_established':len(v0['links_not_established']),'resolved_at_posthoc_chain_linkage_level':resolved,'narrowed_but_gap_remains':open_gaps,'current_gap_count':open_gaps,'fully_closed_without_residual_boundary':0}
 evidence={'execution_log_chain_recheck':chain_pin,'replay_sidecar_recheck':replay_pin,'round7_byte_import_recheck':r7_pin}
 return out,evidence,inv
def build(repo=Path('.')):
 v0=build_v0(repo);links,evidence,inv=final_state(repo,v0);d=dict(v0);d['schema']=S;d['links_not_established_final_state']=links;d['final_state_evidence']=evidence;d['final_state_inventory']=inv;d['boundary']='trust stratification inventory only; post-hoc chain linkage resolution is not original capture; independent recomputation is finite structural evidence, never correctness, semantic equivalence, translation correctness, approval, production readiness, or outcome-quality evidence'
 return d
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path,nargs='?',default=Path('.'));ap.add_argument('output',type=Path);a=ap.parse_args();a.output.write_text(json.dumps(build(a.repo),sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
