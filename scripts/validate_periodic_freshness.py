#!/usr/bin/env python3
"""Validate freshness of periodic post-adoption verification captures."""
import argparse,hashlib,json,sys
from datetime import datetime,timezone
from pathlib import Path

SCHEMA='mumei-audit-consumer-pilot.periodic-freshness-validation/v0'
BOUNDARY='periodic freshness process evidence only — never correctness, adequacy, approval, detection, resolution, separation, defect absence, or semantic-equivalence evidence'

def sha(p):
 b=p.read_bytes(); return hashlib.sha256(b).hexdigest(),len(b)
def parse_time(x):
 if not isinstance(x,str): return None
 try:return datetime.fromisoformat(x.replace('Z','+00:00')).astimezone(timezone.utc)
 except ValueError:return None

def validate(run_metadata,artifact_root,execution_started_at):
 problems=[];start=parse_time(execution_started_at)
 if start is None:problems.append('execution_started_at: malformed')
 required={'databaseId','status','conclusion','createdAt','updatedAt','url'}
 if not isinstance(run_metadata,dict) or not required<=set(run_metadata):problems.append('run metadata: required keys absent')
 else:
  created=parse_time(run_metadata.get('createdAt'));updated=parse_time(run_metadata.get('updatedAt'))
  if created is None or updated is None:problems.append('run metadata: malformed timestamps')
  elif start is not None and created<start:problems.append('run is stale: created before execution start')
  if run_metadata.get('status')!='completed' or run_metadata.get('conclusion')!='success':problems.append('run is not a completed success')
 root=Path(artifact_root)
 index_path=root/'index.json'
 try:index=json.loads(index_path.read_text())
 except (OSError,json.JSONDecodeError):index=None;problems.append('artifact index absent or invalid')
 entries=[]
 if isinstance(index,dict):
  entries=index.get('entries') if isinstance(index.get('entries'),list) else []
  if not entries:problems.append('artifact index entries absent')
  for i,e in enumerate(entries):
   lab=f'entries[{i}]'
   if not isinstance(e,dict):problems.append(lab+': object required');continue
   if e.get('exit_code')!=0 or e.get('status')!='success':problems.append(lab+': fresh verify not successful')
   for key in ('stdout','stderr'):
    rel=e.get(key)
    if not isinstance(rel,str) or not rel or Path(rel).is_absolute() or '..' in Path(rel).parts:
     problems.append(lab+'.'+key+': unsafe or missing path');continue
    # workflow stores paths as periodic-verification/name while artifact root is the extracted directory
    name=Path(rel).name
    p=root/name
    if not p.is_file():problems.append(lab+'.'+key+': bytes absent')
 result={'schema':SCHEMA,'outcome':'verified' if not problems else 'not_established','freshness':'execution-start-or-later' if not problems else 'not_established','problems':problems,'boundary':BOUNDARY}
 return result,0 if not problems else 1

def pin_artifacts(artifact_root):
 root=Path(artifact_root);out=[]
 for p in sorted(root.rglob('*')):
  if p.is_file():
   h,n=sha(p);out.append({'path':str(p.relative_to(root)),'sha256':h,'byte_count':n})
 return out

def main():
 ap=argparse.ArgumentParser();ap.add_argument('run_metadata',type=Path);ap.add_argument('artifact_root',type=Path);ap.add_argument('execution_started_at');ap.add_argument('--capture-record',type=Path);a=ap.parse_args()
 try:meta=json.loads(a.run_metadata.read_text())
 except (OSError,json.JSONDecodeError):meta={}
 r,c=validate(meta,a.artifact_root,a.execution_started_at)
 if a.capture_record:
  rec={'schema':'mumei-audit-consumer-pilot.periodic-freshness-capture/v0','run_metadata':meta,'validation':r,'artifact_digests':pin_artifacts(a.artifact_root),'boundary':BOUNDARY}
  a.capture_record.parent.mkdir(parents=True,exist_ok=True);a.capture_record.write_text(json.dumps(rec,indent=2,sort_keys=True)+'\n')
 print(json.dumps(r,indent=2,sort_keys=True));return c
if __name__=='__main__':sys.exit(main())
