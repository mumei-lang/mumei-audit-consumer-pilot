#!/usr/bin/env python3
"""One-row exact-binary verifier transcript canary for iteration-2."""
import argparse, hashlib, json, re, subprocess, sys, tempfile
from pathlib import Path
import validate_iteration2_replay_sidecar as sidecar

RESULT_SCHEMA='mumei-audit-consumer-pilot.iteration2-one-row-replay-canary/v0'
def sha(b): return hashlib.sha256(b).hexdigest()
def load(p): return json.loads(p.read_text())
def substitute(text,atom,req,ens):
 m=re.search(rf'^(?:trusted\s+)?atom\s+{re.escape(atom)}\s*\(',text,re.M)
 if not m: return None
 b=text.find('body:',m.start())
 header=text[m.start():b]
 rm=re.search(r'^(\s*requires:\s*)(.*);\s*$',header,re.M); em=re.search(r'^(\s*ensures:\s*)(.*);\s*$',header,re.M)
 if b<0 or not rm or not em or rm.end(2)>em.start(2): return None
 nh=header[:rm.start(2)]+req+header[rm.end(2):em.start(2)]+ens+header[em.end(2):]
 return text[:m.start()]+nh+text[b:]
def verify(binary,text):
 with tempfile.TemporaryDirectory(prefix='it2-canary-') as td:
  p=Path(td)/'case.mm'; p.write_text(text)
  try: proc=subprocess.run([str(binary),'verify','--json','case.mm'],cwd=td,capture_output=True,text=True,timeout=120,env={'PATH':'/usr/bin:/bin'})
  except (OSError,subprocess.TimeoutExpired) as e: return {'outcome':'inconclusive','status':f'environment failure: {type(e).__name__}','failure_kind':'environment_failure','diagnostics':[]}
  try: doc=json.loads(proc.stdout[proc.stdout.index('{'):]) if '{' in proc.stdout else None
  except json.JSONDecodeError: doc=None
  diags=[] if not isinstance(doc,dict) else [{'atom':d.get('atom',''),'code':d.get('code',''),'message':str(d.get('message',''))[:300]} for d in doc.get('diagnostics',[]) if d.get('severity','error')=='error']
  status=str((doc or {}).get('status',''))
  if status=='success' and proc.returncode==0: outcome='proven'
  elif status=='failed' and diags: outcome='refuted'
  else: outcome='inconclusive'
  out={'outcome':outcome,'status':status,'diagnostics':diags,'budget_seconds':120}
  if outcome=='inconclusive': out['failure_kind']='environment_failure' if (doc or {}).get('infra_errors') else 'inconclusive'
  return out
def replay(bundle,sc,defect,run):
 problems=[]; sv,code=sidecar.validate(sc)
 if code: problems += ['sidecar: '+p for p in sv['problems']]
 man=load(sc/'REPLAY_SIDECAR.json'); bundle=Path(bundle); cand=load(bundle/'candidates'/defect/f'run{run}.json')
 ev=load(bundle/'iteration2'/'row-evidence'/defect/f'run{run}')
 pe=next((x for x in man['ports'] if x['id']==defect and x['run']==run),None)
 if pe is None: problems.append('canary: sidecar port entry absent'); pe={'buggy':{'path':''},'fixed':{'path':''}}
 raw={}
 for variant in ('buggy','fixed'):
  pp=sc/pe[variant]['path']; rendered=substitute(pp.read_text(),cand['atom'],cand['requires'],cand['ensures'])
  if rendered is None: problems.append(f'canary: {variant} substitution failed'); continue
  if sha(rendered.encode())!=ev[f'rendered_{variant}_sha256']: problems.append(f'canary: rendered_{variant}_sha256 mismatch')
  got=verify((sc/man['executor']['path']).resolve(),rendered); expected=ev[f'{variant}_verify_raw']
  if got!=expected: problems.append(f'canary: {variant} verifier transcript mismatch expected={json.dumps(expected,sort_keys=True)} actual={json.dumps(got,sort_keys=True)}')
  raw[variant]=got
 out={'schema':RESULT_SCHEMA,'outcome':'verified' if not problems else 'not_established','consumer_verified':['exact pinned binary invocation of one row','rendered source digest agreement','raw verifier transcript agreement'] if not problems else [],'producer_declared_not_consumer_verified':['verifier correctness/build provenance','full measurement replay','semantic adequacy, correctness, approval, resolution, separation, detection, and semantic equivalence'],'problems':problems,'post_replacement_buggy_outcome':raw.get('buggy',{}).get('outcome'),'post_replacement_fixed_outcome':raw.get('fixed',{}).get('outcome')}
 return out,0 if not problems else 1
def main():
 a=argparse.ArgumentParser(); a.add_argument('bundle',type=Path); a.add_argument('sidecar',type=Path); a.add_argument('defect'); a.add_argument('run',type=int); x=a.parse_args(); r,c=replay(x.bundle,x.sidecar,x.defect,x.run); print(json.dumps(r,indent=2,sort_keys=True)); return c
if __name__=='__main__': sys.exit(main())
