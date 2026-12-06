#!/usr/bin/env python3
import argparse,hashlib,json
from pathlib import Path
S='mumei-audit-consumer-pilot.consumer-trust-report/v0'
def strict(p):
 def pairs(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=pairs)
def pin(repo,path):
 path=str(path);b=(repo/path).read_bytes();return {'path':path,'sha256':hashlib.sha256(b).hexdigest(),'byte_count':len(b)}
def load_rows(repo,matrix_path=Path('metrics/evidence-join-longitudinal/v0.json')):
 matrix=strict(repo/matrix_path)
 rows=[]
 for row in matrix['rows']:
  rows.append((row,strict(repo/row['path'])))
 return matrix,rows
def edge_record(join,e):
 return {'join_id':join['join_id'],'edge_id':e['edge_id'],'edge_kind':e['edge_kind'],'taxonomy':e['taxonomy'],'establishment':e['establishment'],'from_artifact':e['from_artifact'],'to_artifact':e['to_artifact'],'subject':e['subject'],'evidence':e['evidence'],'consumer_opt_in':e['consumer_opt_in']}
def link_record(join,u):
 key=json.dumps([join['join_id'],u.get('artifact_pair'),u.get('reason')],sort_keys=True,separators=(',',':'))
 lid=join['join_id']+':'+hashlib.sha256(key.encode()).hexdigest()[:16]
 return {'link_id':lid,'join_id':join['join_id'],'artifact_pair':u['artifact_pair'],'subject':u['subject'],'reason':u['reason'],'required_evidence':u['required_evidence'],'blocking':u['blocking']}
def build(repo=Path('.')):
 matrix,rows=load_rows(repo)
 independent=[];producer=[];not_established=[];links=[];assumed_count=0
 for row,join in rows:
  for e in join['edges']:
   r=edge_record(join,e)
   if e['taxonomy']=='finite_observation' and e['establishment']=='established' and e['edge_kind']=='independent_recomputation':independent.append(r)
   elif e['taxonomy']=='producer_declared' or e['establishment']=='producer_declared':producer.append(r)
   elif e['establishment'] in {'not_established','unsupported'} or e['taxonomy']=='unsupported':not_established.append(r)
   elif e['taxonomy']=='assumed_correspondence' and e['consumer_opt_in'] is not True:not_established.append(r)
   if e['taxonomy']=='assumed_correspondence':assumed_count+=1
  for u in join['unresolved']:links.append(link_record(join,u))
 matrix_pin=pin(repo,Path('metrics/evidence-join-longitudinal/v0.json'))
 return {'schema':S,'target_scope':'rounds 4-7 and machine-tv evidence joins','source_matrix':matrix_pin,'independent_recomputation':independent,'producer_declaration':producer,'not_established':not_established,'links_not_established':links,'assumed_correspondence_policy':{'accepted_without_consumer_opt_in':False,'assumed_edges_in_scope':assumed_count},'inventory':{'join_count':len(rows),'independent_recomputation':len(independent),'producer_declaration':len(producer),'not_established':len(not_established),'links_not_established':len(links)},'boundary':'trust stratification inventory only; independent recomputation is finite structural evidence, never correctness, semantic equivalence, translation correctness, approval, production readiness, or outcome-quality evidence'}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path,nargs='?',default=Path('.'));ap.add_argument('output',type=Path);a=ap.parse_args();a.output.write_text(json.dumps(build(a.repo),sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
