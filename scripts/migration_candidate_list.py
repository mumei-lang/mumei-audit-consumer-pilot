#!/usr/bin/env python3
"""Build and validate migration candidate-list/count-consistency artifacts."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

SCHEMA='mumei-audit-consumer-pilot.migration-candidate-list/v0'
RESULT_SCHEMA='mumei-audit-consumer-pilot.migration-candidate-list-validation/v0'
STATES={'blocked','ready_for_human_review','operational_error'}
MIGRATION_SCHEMAS={'mumei-agent.migration-execution/v0','mumei.migration-execution/v1'}
DISPOSITIONS={'reject','defer','adopt-with-edits','adopt-unchanged'}
BOUNDARY='candidate-list/count-consistency evidence only — never correctness, adequacy, approval, detection, resolution, separation, or semantic-equivalence evidence'
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def strict(path):
 def hook(pairs):
  out={}
  for k,v in pairs:
   if k in out:raise ValueError('duplicate key '+k)
   out[k]=v
  return out
 return json.loads(path.read_text(),object_pairs_hook=hook)
def build(migration_json,out,id_prefix=''):
 src=migration_json.read_bytes(); doc=json.loads(src)
 probs=[]
 if doc.get('schema') not in MIGRATION_SCHEMAS:probs.append('migration execution schema mismatch')
 entries=[]
 for c in doc.get('candidates') or []:
  fn=c.get('function_name')
  if not isinstance(fn,str) or not fn:probs.append('candidate missing function_name');continue
  state=c.get('execution_state')
  if state not in STATES:probs.append(f'{fn}: unknown execution_state')
  gm=c.get('generated_mm') if isinstance(c.get('generated_mm'),dict) else {}
  entry={'candidate_id':id_prefix+fn,'function_name':fn,'execution_state':state,'generated_mm_sha256':gm.get('sha256') if isinstance(gm.get('sha256'),str) else None}
  entry['candidate_digest']=sha(canon({'candidate_id':entry['candidate_id'],'execution_state':state,'generated_mm_sha256':entry['generated_mm_sha256']}))
  entries.append(entry)
 if len({x['candidate_id'] for x in entries})!=len(entries):probs.append('duplicate candidate_id')
 counts={s:sum(1 for x in entries if x['execution_state']==s) for s in sorted(STATES)}
 summary=doc.get('summary') or {}
 if summary.get('candidate_count')!=len(entries):probs.append('source summary candidate_count mismatch')
 for s,n in counts.items():
  if summary.get(s)!=n:probs.append(f'source summary {s} count mismatch')
 artifact={'schema':SCHEMA,'source_artifact':{'path':str(migration_json),'sha256':sha(src),'byte_count':len(src)},'candidate_count':len(entries),'counts':counts,'candidates':sorted(entries,key=lambda x:x['candidate_id']),'boundary':BOUNDARY}
 out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(canon(artifact)+b'\n')
 return {'status':'completed' if not probs else 'invalid','problems':probs,'artifact':str(out),'candidate_count':len(entries)}
def validate(candidate_list,review_record):
 probs=[]
 try:cl=strict(candidate_list)
 except (OSError, ValueError, json.JSONDecodeError) as e:return {'schema':RESULT_SCHEMA,'outcome':'not_established','problems':['candidate list unreadable/invalid JSON: '+type(e).__name__]},1
 if set(cl)!={'schema','source_artifact','candidate_count','counts','candidates','boundary'}:probs.append('candidate-list exact keys violation')
 if cl.get('schema')!=SCHEMA:probs.append('candidate-list schema mismatch')
 if cl.get('boundary')!=BOUNDARY:probs.append('candidate-list boundary mismatch')
 rows=cl.get('candidates') if isinstance(cl.get('candidates'),list) else []
 if cl.get('candidate_count')!=len(rows):probs.append('candidate_count mismatch')
 counts={s:sum(1 for x in rows if isinstance(x,dict) and x.get('execution_state')==s) for s in sorted(STATES)}
 if cl.get('counts')!=counts:probs.append('counts do not recompute')
 ids=[]
 for x in rows:
  if not isinstance(x,dict):probs.append('candidate row not object');continue
  ids.append(x.get('candidate_id'))
  expect=sha(canon({'candidate_id':x.get('candidate_id'),'execution_state':x.get('execution_state'),'generated_mm_sha256':x.get('generated_mm_sha256')}))
  if x.get('candidate_digest')!=expect:probs.append(f"{x.get('candidate_id')}: candidate_digest mismatch")
 if len(set(ids))!=len(ids) or not all(isinstance(x,str) and x for x in ids):probs.append('candidate_id missing or duplicate')
 try:rr=strict(review_record)
 except (OSError, ValueError, json.JSONDecodeError) as e:rr=None;probs.append('review record unreadable/invalid JSON: '+type(e).__name__)
 if isinstance(rr,dict):
  ds=rr.get('candidate_dispositions')
  if not isinstance(ds,list):probs.append('candidate_dispositions missing')
  else:
   seen={}
   for d in ds:
    if not isinstance(d,dict) or not isinstance(d.get('candidate'),str) or d.get('disposition') not in DISPOSITIONS or not isinstance(d.get('rationale'),str) or not d.get('rationale'):
     probs.append('malformed disposition row');continue
    if d['candidate'] in seen:probs.append('duplicate disposition for '+d['candidate'])
    seen[d['candidate']]=d['disposition']
   missing=sorted(set(ids)-set(seen));extra=sorted(set(seen)-set(ids))
   if missing or extra:probs.append(f'disposition count consistency mismatch missing={missing} extra={extra}')
 out={'schema':RESULT_SCHEMA,'outcome':'verified' if not probs else 'not_established','candidate_count':len(rows),'disposition_count':len((rr or {}).get('candidate_dispositions') or []) if isinstance(rr,dict) else 0,'boundary':BOUNDARY,'problems':probs}
 return out,0 if not probs else 1
def main():
 p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True)
 b=sub.add_parser('build');b.add_argument('migration_json',type=Path);b.add_argument('output',type=Path);b.add_argument('--id-prefix',default='')
 v=sub.add_parser('validate');v.add_argument('candidate_list',type=Path);v.add_argument('review_record',type=Path)
 a=p.parse_args()
 if a.cmd=='build':r=build(a.migration_json,a.output,a.id_prefix);print(json.dumps(r,indent=2,sort_keys=True));return 0 if r['status']=='completed' else 1
 r,c=validate(a.candidate_list,a.review_record);print(json.dumps(r,indent=2,sort_keys=True));return c
if __name__=='__main__':sys.exit(main())
