#!/usr/bin/env python3
"""Validate freshness of periodic post-adoption verification captures."""
import argparse,hashlib,json,os,stat as _stat,sys,tempfile
from datetime import datetime,timezone
from pathlib import Path

try:
 from evidence_containment import bundle_entry_gate
except ImportError:
 from scripts.evidence_containment import bundle_entry_gate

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
 # Read-side closure: the extracted artifact root is consumer evidence.
 # Whole-tree no-follow contamination gate (symlink/non-regular/FIFO/socket,
 # root or in-tree parent symlinks) runs before ANY byte is read — a
 # contaminated tree hard-stops validation with zero bytes read rather than
 # reading through a pre-planted carrier. Ordinary absence (no index, no
 # stdout bytes) is not contamination and keeps its legacy problem surface.
 # Root selection itself is trusted deployer/CI input; components above the
 # root are out of scope by threat model.
 gate_problems=[]
 contaminated=bundle_entry_gate(root,'periodic artifact root',gate_problems)
 if contaminated:
  problems.append('artifact tree contamination — zero bytes read: '+'; '.join(gate_problems[:3]))
 index_path=root/'index.json'
 index=None
 if not contaminated:
  try:index=json.loads(index_path.read_text())
  except (OSError,json.JSONDecodeError):problems.append('artifact index absent or invalid')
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
 root=Path(artifact_root)
 # Same zero-byte closure as validate(): digest pinning must never read
 # through a pre-planted symlink victim or block on a non-regular carrier.
 # Hard-stop raise: a contaminated tree yields no digests at all rather than
 # pinning containment-external bytes into a capture record.
 gate_problems=[]
 if bundle_entry_gate(root,'periodic artifact root',gate_problems):
  raise ValueError('artifact tree contamination — zero bytes read: '+'; '.join(gate_problems[:3]))
 out=[]
 for p in sorted(root.rglob('*')):
  if p.is_file():
   h,n=sha(p);out.append({'path':str(p.relative_to(root)),'sha256':h,'byte_count':n})
 return out

def capture_write_problems(target):
 """Fail-closed closure for the operator-specified capture-record write
 target, without writing anything. Scope, explicit: the output path is
 operator-specified trusted deployer input — only the target itself and its
 immediate parent component are closed here; upper components are the
 deployer's controlled directory tree and defending arbitrary whole-path
 state would overclaim. What IS closed: a symlinked target (never
 overwritten through to a victim), a symlinked immediate parent, and a
 non-regular existing target (FIFO/socket/device)."""
 target=Path(target)
 if target.parent.is_symlink():
  return ['capture record parent component is a symlink — never followed']
 try:
  st=os.lstat(target)
 except OSError:
  return []
 if _stat.S_ISLNK(st.st_mode):
  return ['capture record target is a symlink — never overwritten through']
 if not _stat.S_ISREG(st.st_mode):
  return ['capture record target is not a regular file (FIFO/socket/device)']
 return []

def write_capture_record(target,text):
 """Atomic-replace write of the derived capture record. The record is a
 re-generable derived artifact, so atomic replace (not write-once) matches
 operational semantics: bytes go to an unpredictable temporary sibling and
 os.replace atomically swaps them in — a crash mid-write leaves either the
 old record or nothing, never a partial file, and a pre-planted symlink
 target is itself replaced rather than followed (the victim behind it is
 never touched). Any closure violation or write failure raises before
 success is reported."""
 problems=capture_write_problems(target)
 if problems:
  raise ValueError('capture record write closure: '+'; '.join(problems))
 target=Path(target)
 target.parent.mkdir(parents=True,exist_ok=True)
 fd,tmp_name=tempfile.mkstemp(dir=target.parent,prefix=target.name+'.',suffix='.tmp-capture-write')
 tmp=Path(tmp_name)
 try:
  with os.fdopen(fd,'w') as handle:handle.write(text)
  os.replace(tmp,target)
 except BaseException:
  try:
   if tmp.exists() or tmp.is_symlink():tmp.unlink()
  except OSError:pass
  raise

def main():
 ap=argparse.ArgumentParser();ap.add_argument('run_metadata',type=Path);ap.add_argument('artifact_root',type=Path);ap.add_argument('execution_started_at');ap.add_argument('--capture-record',type=Path);a=ap.parse_args()
 try:meta=json.loads(a.run_metadata.read_text())
 except (OSError,json.JSONDecodeError):meta={}
 r,c=validate(meta,a.artifact_root,a.execution_started_at)
 if a.capture_record:
  rec={'schema':'mumei-audit-consumer-pilot.periodic-freshness-capture/v0','run_metadata':meta,'validation':r,'artifact_digests':pin_artifacts(a.artifact_root),'boundary':BOUNDARY}
  write_capture_record(a.capture_record,json.dumps(rec,indent=2,sort_keys=True)+'\n')
 print(json.dumps(r,indent=2,sort_keys=True));return c
if __name__=='__main__':sys.exit(main())
