#!/usr/bin/env python3
import argparse,hashlib,json,shutil
from pathlib import Path
OUT='mumei-audit-consumer-pilot.weekly-capture-preflight/v0'
def strict(p):
 def h(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=h)
def preflight(repo=Path('.'),profile_path=None,tool_lookup=None):
 profile_path=profile_path or repo/'profiles/weekly-capture-preflight/v0.json';tool_lookup=tool_lookup or shutil.which;pr=[]
 try:p=strict(profile_path)
 except Exception:return out(['profile strict json unreadable'])
 if set(p)!={'schema','pins','required_tools','evidence_root','boundary'}:pr.append('profile exact keys violation')
 if p.get('schema')!='mumei-audit-consumer-pilot.weekly-capture-preflight-pins/v0':pr.append('profile schema mismatch')
 pins=p.get('pins') if isinstance(p.get('pins'),list) else []
 if len(pins)!=3:pr.append('pin count mismatch')
 for i,a in enumerate(pins):
  if not isinstance(a,dict) or set(a)!={'path','sha256','byte_count'}:pr.append(f'pin {i} exact keys violation');continue
  path=a.get('path');safe=isinstance(path,str) and path and not Path(path).is_absolute() and '..' not in Path(path).parts
  if not safe or not (repo/path).is_file():pr.append(f'pin {i} missing or unsafe');continue
  b=(repo/path).read_bytes()
  if hashlib.sha256(b).hexdigest()!=a.get('sha256') or len(b)!=a.get('byte_count'):pr.append(f'pin {i} digest mismatch')
 for t in p.get('required_tools',[]) if isinstance(p.get('required_tools'),list) else []:
  if not tool_lookup(t):pr.append(f'required tool unavailable: {t}')
 root=repo/p.get('evidence_root','')
 if not root.is_dir():pr.append('evidence root missing')
 rb=repo/'docs/analysis/2026-12-06-weekly-capture-final-execution-runbook.md'
 if rb.is_file():
  text=rb.read_text()
  for needle in ['capture_weekly_lane_observation.py','validate_weekly_lane_observation.py','evidence/weekly-lane-observations/2026-12-07-execution-chain-first']:
   if needle not in text:pr.append(f'runbook missing handoff step: {needle}')
 return out(pr,{'pins':len(pins),'tools':len(p.get('required_tools',[])) if isinstance(p.get('required_tools'),list) else 0,'evidence_root_present':root.is_dir()})
def out(pr,inv=None):
 r={'schema':OUT,'outcome':'verified' if not pr else 'not_established','problems':pr,'boundary':'weekly capture pre-flight structural gate only; never capture success, lane correctness, reliability, productivity, or outcome-quality evidence'}
 if inv:r['inventory']=inv
 return r
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path,nargs='?',default=Path('.'));a=ap.parse_args();print(json.dumps(preflight(a.repo),sort_keys=True))
if __name__=='__main__':main()
