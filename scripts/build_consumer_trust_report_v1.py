#!/usr/bin/env python3
"""Build consumer trust report v1 with final links_not_established state overlay."""
import argparse,hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from build_consumer_trust_report import build as build_v0
from validate_execution_log_chain_recheck import validate as validate_chain
from validate_replay_sidecar_recheck import validate as validate_replay
from validate_round7_byte_import_recheck import validate as validate_r7
S='mumei-audit-consumer-pilot.consumer-trust-report/v1'
def pin(repo,path):
 b=(repo/path).read_bytes();return {'path':str(path),'sha256':hashlib.sha256(b).hexdigest(),'byte_count':len(b)}
def load_json(repo,path):return json.loads((repo/path).read_text())
def lane_key(join):
 if join.startswith('round7-'):return 'round7_'+join.split('-')[1]
 return join.replace('-real-v0','')
def artifact_verified(result):return isinstance(result,dict) and result.get('outcome')=='verified' and not result.get('problems')
def chain_support(chain,join):
 lane=chain.get('lanes',{}).get(lane_key(join),{});clo=lane.get('generation_to_measurement_closure',{});b=lane.get('byte_reverification',{})
 return lane.get('events_match_producer') is True and clo.get('complete') is True and clo.get('candidate_digests_total')==clo.get('referenced_in_measurement') and b.get('mismatch')==0 and b.get('absent')==0 and b.get('no_digest')==0 and lane.get('source_evidence_pin',{}).get('complete') is True
def r7_support(r7,join):
 lane=r7.get('chains',{}).get(lane_key(join).replace('round7_',''),{});b=lane.get('byte_reverification',{})
 expected=58 if 'naturalistic' in join else 29
 return lane.get('independent_closure_hits')==expected and lane.get('closure_rows_exact') is True and lane.get('reference_multiset_exact') is True and b.get('mismatch')==0 and b.get('non_synthetic_absent')==0 and b.get('synthetic_marker_absent')==1
def replay_support(replay,join):
 a=replay.get('producer_claim_assessment',{})
 return a.get('reconstruction_reports_committed') is True and a.get('replay_outcome_counts_independently_verifiable') is True
def final_state(repo,v0):
 chain_pin=pin(repo,Path('metrics/execution-log-chain-recheck/v0.json'));replay_pin=pin(repo,Path('metrics/replay-sidecar-recheck/v0.json'));r7_pin=pin(repo,Path('metrics/round7-byte-import-recheck/v0.json'));chain=load_json(repo,Path(chain_pin['path']));replay=load_json(repo,Path(replay_pin['path']));r7=load_json(repo,Path(r7_pin['path']));chain_valid=artifact_verified(validate_chain(repo,repo/chain_pin['path']));replay_valid=artifact_verified(validate_replay(repo,repo/replay_pin['path']));r7_valid=artifact_verified(validate_r7(repo,repo/r7_pin['path']))
 out=[];resolved=open_gaps=narrowed=insufficient=0
 for link in v0['links_not_established']:
  pair=link.get('artifact_pair') or [];join=link.get('join_id','')
  if pair and pair[0]=='generation-evidence':
   support=['execution-log chain consumer re-check'] + (['round7 byte-import consumer re-check'] if join.startswith('round7-') else [])
   supported=chain_valid and chain_support(chain,join) and (r7_valid and r7_support(r7,join) if join.startswith('round7-') else True)
   if supported:
    entry={'link_id':link['link_id'],'join_id':join,'link_class':'execution-log causal chain','resolution_state':'resolved_at_posthoc_chain_linkage_level','counts_as_current_gap':False,'supporting_evidence':support,'residual_boundary':'resolution is limited to normalized post-hoc chain-of-custody linkage; it is not original raw execution-log capture, and llm_request_id remains never captured/unrecoverable','remaining_required_evidence':['original capture fields that were never recorded, if a future policy requires original-capture provenance']}
    resolved+=1
   else:
    entry={'link_id':link['link_id'],'join_id':join,'link_class':'execution-log causal chain','resolution_state':'insufficient_support_gap_remains','counts_as_current_gap':True,'supporting_evidence':support,'residual_boundary':'cited supporting artifacts do not independently establish the complete post-hoc chain linkage for this link','remaining_required_evidence':link.get('required_evidence',[])}
    insufficient+=1;open_gaps+=1
  elif pair and pair[0]=='candidates-manifest':
   support=(['replay reconstruction reports consumer re-check'] if join in {'round4-real-v0','round5-real-v0','round6-real-v0'} else ['round7 byte-import consumer re-check'])
   supported=replay_valid and replay_support(replay,join) if join in {'round4-real-v0','round5-real-v0','round6-real-v0'} else (r7_valid and r7_support(r7,join))
   state='narrowed_but_gap_remains' if supported else 'insufficient_support_gap_remains'
   residual='replay counts or byte-complete inputs are independently narrowed where cited, but fresh exact-executor re-execution is still not established because complete sidecar bytes, executor bytes, and a digest-pinned invocation environment are absent' if supported else 'cited supporting artifacts do not independently establish the claimed replay-count or byte-input narrowing; fresh exact-executor re-execution also remains unestablished'
   entry={'link_id':link['link_id'],'join_id':join,'link_class':'exact-executor replay environment','resolution_state':state,'counts_as_current_gap':True,'supporting_evidence':support,'residual_boundary':residual,'remaining_required_evidence':['complete replay sidecar bytes','executor bytes','digest-pinned invocation environment']}
   narrowed+=1 if supported else 0;insufficient+=0 if supported else 1;open_gaps+=1
  else:
   entry={'link_id':link['link_id'],'join_id':join,'link_class':'unclassified','resolution_state':'unclassified_gap','counts_as_current_gap':True,'supporting_evidence':[],'residual_boundary':'unclassified links never silently close','remaining_required_evidence':link.get('required_evidence',[])}
   insufficient+=1;open_gaps+=1
  out.append(entry)
 inv={'original_links_not_established':len(v0['links_not_established']),'resolved_at_posthoc_chain_linkage_level':resolved,'narrowed_but_gap_remains':narrowed,'insufficient_support_gap_remains':insufficient,'current_gap_count':open_gaps,'fully_closed_without_residual_boundary':0}
 evidence={'execution_log_chain_recheck':chain_pin,'replay_sidecar_recheck':replay_pin,'round7_byte_import_recheck':r7_pin}
 return out,evidence,inv
def build(repo=Path('.')):
 v0=build_v0(repo);links,evidence,inv=final_state(repo,v0);d=dict(v0);d['schema']=S;d['links_not_established_final_state']=links;d['final_state_evidence']=evidence;d['final_state_inventory']=inv;d['boundary']='trust stratification inventory only; post-hoc chain linkage resolution is not original capture; independent recomputation is finite structural evidence, never correctness, semantic equivalence, translation correctness, approval, production readiness, or outcome-quality evidence'
 return d
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path,nargs='?',default=Path('.'));ap.add_argument('output',type=Path);a=ap.parse_args();a.output.write_text(json.dumps(build(a.repo),sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
