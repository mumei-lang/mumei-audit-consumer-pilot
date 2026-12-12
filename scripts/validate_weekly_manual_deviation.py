#!/usr/bin/env python3
"""Fail-closed structural validator for the explicitly labeled manual-deviation capture.

This never validates the manual run as the pre-registered weekly schedule observation.
"""
import argparse, hashlib, json, os
from pathlib import Path

try:
 import evidence_containment as ec
except ImportError:
 import sys as _sysc
 _sysc.path.insert(0,str(Path(__file__).resolve().parent))
 import evidence_containment as ec

# Exact pre-migration validator digest accepted as a machinery-version binding
# for historical captures: the pinned evidence was genuinely captured and
# validated with that script version. Not a proof of current verifier bytes;
# unknown or arbitrary digests fail.
HISTORICAL_VALIDATION_DIGESTS={'ed48ceef637f6b9d863f5f2a54e38e210a88646bf40e2dba2a6ac6c00b147759'}

DEVIATION_KEYS={"schema","deviation_id","run_id","target_repository","workflow_path","created_at","capture_root","capture_script_sha256","validation_script_sha256","deviation_reason","weekly_observation_boundary","actor"}
WORKFLOW_RUN_KEYS={"repository","run_id","workflow_id","run_number","run_attempt","name","path","head_sha","event","status","conclusion","created_at","updated_at","html_url"}
MANIFEST_KEYS={"schema","observation_id","captured_at","files"}
FILE_KEYS={"path","sha256","byte_count"}
ARTIFACT_INVENTORY_KEYS={"artifacts","note"}
ARTIFACT_BASE_KEYS={"id","name","size_in_bytes","expired"}
LOG_CAPTURE_KEYS={"schema","run_id","captured_at","sha256","byte_count"}
ZIP_INVENTORY_KEYS={"schema","artifact_path","classification","valid","problems","entries"}
ZIP_ENTRY_KEYS={"name","compressed_size","uncompressed_size","crc32","sha256","byte_count","problems"}
REQUIRED={"deviation-record.json","workflow-run.json","jobs.json","artifact-inventory.json","workflow.yml","logs.zip","logs-capture.json"}
BOUNDARY="manual-deviation structural evidence only; never the pre-registered weekly schedule observation, lane correctness, reliability, adequacy, detection, approval, productivity, or outcome-quality evidence"

def sha_bytes(b):return hashlib.sha256(b).hexdigest()
def digest(p):
 b=p.read_bytes();return sha_bytes(b),len(b)
def load(p,problems,label):
 def hook(pairs):
  out={}
  for k,v in pairs:
   if k in out:raise ValueError('duplicate key')
   out[k]=v
  return out
 try:return json.loads(p.read_text(),object_pairs_hook=hook)
 except Exception as e:problems.append(f"{label}: unreadable strict json");return None
def exact(obj,keys,label,problems):
 if not isinstance(obj,dict):problems.append(f"{label}: object required");return False
 if set(obj)!=keys:problems.append(f"{label}: exact keys violation");return False
 return True
def is_hex64(x):return isinstance(x,str) and len(x)==64 and all(c in '0123456789abcdef' for c in x)
def script_digest(repo,rel):
 p=repo/rel
 return sha_bytes(p.read_bytes()) if p.is_file() else None

def validate(root:Path,repo_root:Path|None=None):
 problems=[];inventory={};required_artifact_manifest_paths=[]
 if ec.bundle_entry_gate(root,'weekly manual deviation capture',problems):
  return {'schema':'mumei-audit-consumer-pilot.weekly-lane-manual-deviation-validation/v0','outcome':'not_established','problems':problems,'inventory':inventory,'boundary':BOUNDARY}
 rec=load(root/'deviation-record.json',problems,'deviation-record')
 wr=load(root/'workflow-run.json',problems,'workflow-run')
 jobs=load(root/'jobs.json',problems,'jobs')
 art=load(root/'artifact-inventory.json',problems,'artifact-inventory')
 logs=load(root/'logs-capture.json',problems,'logs-capture')
 man=load(root/'capture-manifest.json',problems,'capture-manifest')
 if exact(rec,DEVIATION_KEYS,'deviation-record',problems):
  if rec['schema']!='mumei-audit-consumer-pilot.weekly-lane-manual-deviation/v0':problems.append('deviation-record schema mismatch')
  if not isinstance(rec['run_id'],int) or rec['run_id']<=0:problems.append('deviation run_id malformed')
  rel=rec['capture_root'].rstrip('/') if isinstance(rec['capture_root'],str) else ''
  if not rel or Path(rel).is_absolute() or '..' in Path(rel).parts:problems.append('deviation capture_root unsafe')
  elif repo_root is not None and os.path.abspath(repo_root/rel)!=os.path.abspath(root):
   problems.append('deviation capture_root does not match capture directory')
  if not is_hex64(rec['capture_script_sha256']) or not is_hex64(rec['validation_script_sha256']):problems.append('deviation script digest malformed')
  if repo_root is None:problems.append('deviation validation requires repository root binding')
  else:
   if script_digest(repo_root,'scripts/capture_weekly_lane_observation.py')!=rec['capture_script_sha256']:problems.append('capture script digest mismatch')
   if script_digest(repo_root,'scripts/validate_weekly_manual_deviation.py')!=rec['validation_script_sha256'] and rec['validation_script_sha256'] not in HISTORICAL_VALIDATION_DIGESTS:problems.append('validation script digest mismatch')
  if 'does not count' not in rec['weekly_observation_boundary'] or 'schedule' not in rec['weekly_observation_boundary']:problems.append('weekly schedule boundary absent')
 if exact(wr,WORKFLOW_RUN_KEYS,'workflow-run',problems):
  if wr['event']!='workflow_dispatch':problems.append('deviation workflow-run event is not workflow_dispatch')
  if wr['status']!='completed':problems.append('deviation workflow-run is not completed')
  if isinstance(rec,dict):
   if wr['run_id']!=rec.get('run_id'):problems.append('deviation run_id mismatch')
   if wr['repository']!=rec.get('target_repository'):problems.append('deviation repository mismatch')
   if wr['path']!=rec.get('workflow_path'):problems.append('deviation workflow path mismatch')
 if not isinstance(jobs,dict) or not isinstance(jobs.get('jobs'),list):problems.append('jobs malformed')
 else:
  inventory['jobs']=len(jobs['jobs'])
  if not jobs['jobs']:problems.append('jobs empty')
  for i,j in enumerate(jobs['jobs']):
   if not isinstance(j,dict) or j.get('status')!='completed':problems.append(f'jobs[{i}] is not completed')
 if exact(logs,LOG_CAPTURE_KEYS,'logs-capture',problems):
  if logs['schema']!='mumei-audit-consumer-pilot.weekly-log-capture/v0':problems.append('logs-capture schema mismatch')
  lp=root/'logs.zip'
  if not lp.is_file():problems.append('logs.zip missing')
  else:
   h,n=digest(lp)
   if h!=logs['sha256'] or n!=logs['byte_count']:problems.append('logs.zip digest or byte count mismatch')
  if isinstance(wr,dict) and logs['run_id']!=wr.get('run_id'):problems.append('logs-capture run_id mismatch')
 if exact(art,ARTIFACT_INVENTORY_KEYS,'artifact-inventory',problems):
  if not isinstance(art['artifacts'],list):problems.append('artifact-inventory artifacts: list required')
  else:
   inventory['artifacts']=len(art['artifacts'])
   for i,a in enumerate(art['artifacts']):
    label=f'artifacts[{i}]'
    if not isinstance(a,dict) or not ARTIFACT_BASE_KEYS.issubset(a.keys()):problems.append(f'{label}: artifact keys violation');continue
    extra=set(a)-ARTIFACT_BASE_KEYS
    if a.get('expired'):
     if extra:problems.append(f'{label}: expired artifact has unexpected fields')
     continue
    if extra!={'path','sha256','byte_count','inventory_path'}:problems.append(f'{label}: non-expired artifact digest fields required');continue
    rel=a['path']
    if not isinstance(rel,str) or '\\' in rel or Path(rel).is_absolute() or '..' in Path(rel).parts:problems.append(f'{label}: unsafe artifact path');continue
    invrel=a['inventory_path']
    if not isinstance(invrel,str) or '\\' in invrel or Path(invrel).is_absolute() or '..' in Path(invrel).parts:problems.append(f'{label}: unsafe inventory path');continue
    required_artifact_manifest_paths.extend([rel,invrel])
    rp=ec.pin_read_problems(root,rel)
    if rp:problems.extend(f'{label}: {m}' for m in rp);continue
    target=root/rel
    if not target.is_file():problems.append(f'{label}: artifact bytes missing');continue
    h,n=digest(target)
    if h!=a['sha256'] or n!=a['byte_count']:problems.append(f'{label}: artifact digest or byte count mismatch')
    irp=ec.pin_read_problems(root,invrel)
    if irp:problems.extend(f'{label}: {m}' for m in irp);continue
    z=load(root/invrel,problems,f'{label}.inventory')
    if exact(z,ZIP_INVENTORY_KEYS,f'{label}.inventory',problems):
     if z['schema']!='mumei-audit-consumer-pilot.weekly-artifact-zip-inventory/v0':problems.append(f'{label}.inventory schema mismatch')
     if z['artifact_path']!=rel or z['classification']!='structural_inventory_only':problems.append(f'{label}.inventory binding mismatch')
     if z['valid'] is not True or z['problems']!=[]:problems.append(f'{label}.inventory structural rejection')
     if not isinstance(z['entries'],list):problems.append(f'{label}.inventory entries malformed')
     else:
      for j,e in enumerate(z['entries']):
       if not isinstance(e,dict) or set(e)!=ZIP_ENTRY_KEYS:problems.append(f'{label}.inventory entries[{j}] exact keys violation')
 if exact(man,MANIFEST_KEYS,'capture-manifest',problems):
  if man['schema']!='mumei-audit-consumer-pilot.weekly-observation-capture/v0':problems.append('capture schema mismatch')
  if isinstance(rec,dict) and man['observation_id']!=rec.get('deviation_id'):problems.append('deviation/manifest id mismatch')
  if not isinstance(man['files'],list) or not man['files']:problems.append('manifest files: non-empty list required')
  else:
   names=[]
   for i,f in enumerate(man['files']):
    if exact(f,FILE_KEYS,f'files[{i}]',problems):
     rel=f['path']
     if isinstance(rel,str):rel=rel.replace('\\','/')
     names.append(rel)
     if not isinstance(rel,str) or Path(rel).is_absolute() or '..' in Path(rel).parts:problems.append(f'files[{i}]: missing or unsafe path');continue
     rp=ec.pin_read_problems(root,rel)
     if rp:problems.extend(f"files[{i}]: {m}" for m in rp);continue
     target=root/rel
     if not target.is_file():problems.append(f'files[{i}]: missing or unsafe path');continue
     h,n=digest(target)
     if h!=f['sha256'] or n!=f['byte_count']:problems.append(f'files[{i}]: digest or byte count mismatch')
   inventory['manifested_files']=len(names)
   for req in sorted(REQUIRED):
    if req not in names:problems.append(f'manifest missing {req}')
   for req in required_artifact_manifest_paths:
    if req not in names:problems.append(f'manifest missing {req}')
 return {'schema':'mumei-audit-consumer-pilot.weekly-lane-manual-deviation-validation/v0','outcome':'verified' if not problems else 'not_established','problems':problems,'inventory':inventory,'boundary':BOUNDARY}

def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo_root',type=Path);ap.add_argument('capture_root',type=Path);a=ap.parse_args();print(json.dumps(validate(a.capture_root,a.repo_root),sort_keys=True))
if __name__=='__main__':main()
