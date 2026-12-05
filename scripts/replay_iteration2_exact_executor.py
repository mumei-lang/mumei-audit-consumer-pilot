#!/usr/bin/env python3
"""Consumer-owned exact executor replay with producer-compatible transcript normalization."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA='mumei-audit-consumer-pilot.iteration2-exact-executor-replay/v1'
BOUNDARY='exact transcript replay evidence only — never correctness, adequacy, approval, verifier correctness, detection, resolution, separation, or semantic-equivalence evidence'
REFUTATION=re.compile(r'^Verification Error: (Postcondition|Call to \S+: precondition|Potential |(Loop )?[Ii]nvariant|[Tt]ermination|[Dd]ecreases)')

def sha(b):return hashlib.sha256(b).hexdigest()
def load(p):return json.loads(Path(p).read_text())

def substitute(text,atom,req,ens):
 m=re.search(rf'^(?:trusted\s+)?atom\s+{re.escape(atom)}\s*\(',text,re.MULTILINE)
 if not m:return None
 b=text.find('body:',m.start())
 header=text[m.start():b]
 rm=re.search(r'^([ \t]*requires:[ \t]*)([\s\S]*?);[ \t]*(?=\n)',header,re.MULTILINE)
 em=re.search(r'^([ \t]*ensures:[ \t]*)([\s\S]*?);[ \t]*(?=\n)',header,re.MULTILINE)
 if b<0 or not rm or not em or rm.end(2)>em.start(2):return None
 nh=header[:rm.start(2)]+req+header[rm.end(2):em.start(2)]+ens+header[em.end(2):]
 return text[:m.start()]+nh+text[b:]

def classify(doc,returncode):
 if doc is None:
  return {'outcome':'inconclusive','status':f'no-json (exit {returncode})','failure_kind':'environment_failure','diagnostics':[]}
 status=str(doc.get('status',''))
 diags=[{'atom':d.get('atom',''),'code':d.get('code',''),'message':str(d.get('message',''))[:300]} for d in doc.get('diagnostics',[]) if d.get('severity','error')=='error']
 if status=='success' and returncode==0:outcome='proven'
 elif status=='failed' and int(doc.get('unverifiable',0) or 0)==0 and int(doc.get('infra_errors',0) or 0)==0:
  outcome='refuted' if diags and all(REFUTATION.search(d['message']) for d in diags) else 'inconclusive'
 else:outcome='inconclusive'
 out={'outcome':outcome,'status':status,'diagnostics':diags}
 if outcome=='inconclusive':
  if int(doc.get('infra_errors',0) or 0):kind='environment_failure'
  elif int(doc.get('unverifiable',0) or 0) or status=='input_error' or any(d.get('code')=='input_error' or 'Unknown function' in d.get('message','') for d in diags):kind='unsupported'
  else:kind='inconclusive'
  out['failure_kind']=kind
 return out

def verify(binary,text,z3lib,timeout=120):
 with tempfile.TemporaryDirectory(prefix='it2-exact-replay-') as td:
  p=Path(td)/'case.mm';p.write_text(text)
  env={'PATH':'/usr/bin:/bin','LD_LIBRARY_PATH':str(z3lib)}
  try:proc=subprocess.run([str(binary),'verify','--json','case.mm'],check=False,cwd=td,capture_output=True,text=True,timeout=timeout,env=env)
  except subprocess.TimeoutExpired:
   return {'outcome':'inconclusive','status':'timeout','failure_kind':'budget_exhausted','diagnostics':[],'budget_seconds':timeout},None
  except OSError as error:
   return {'outcome':'inconclusive','status':f'verifier startup failed ({type(error).__name__})','failure_kind':'environment_failure','diagnostics':[],'budget_seconds':timeout},None
  try:doc=json.loads(proc.stdout[proc.stdout.index('{'):]) if '{' in proc.stdout else None
  except json.JSONDecodeError:doc=None
  out=classify(doc,proc.returncode);out['budget_seconds']=timeout
  z3v=(doc or {}).get('z3_version') if isinstance(doc,dict) else None
  return out,z3v

def diff_class(expected,got):
 keys=sorted(set(expected)|set(got));diff=[k for k in keys if expected.get(k)!=got.get(k)]
 if not diff:return {'class':'equal','differing_keys':[]}
 semantic={'outcome','failure_kind'}
 if any(k in semantic for k in diff):cls='semantic-outcome-difference'
 elif set(diff)<={'status','diagnostics'}:cls='transcript-payload-difference'
 else:cls='envelope-or-budget-difference'
 return {'class':cls,'differing_keys':diff,'expected':{k:expected.get(k) for k in diff},'got':{k:got.get(k) for k in diff}}

def replay(bundle,sc,expected_z3='4.14.1.0'):
 man=load(sc/'sidecar_manifest.json');binary=(sc/man['executor']['file']).resolve();z3lib=sc/'z3-runtime'/'lib'
 rows=[]
 for report in ('training','confirmatory','held_out','auxiliary'):
  rp=bundle/f'report.{report}.json'
  if rp.is_file():
   rows.extend(load(rp)['rows'])
 results={'schema':SCHEMA,'boundary':BOUNDARY,'rows':0,'verified':0,'problems':[],'mismatch_details':[],'z3_unpinned':[]}
 for row in rows:
  cid=row['cohort_key']['id'];run=row['cohort_key']['run'];key=f'{cid}/run{run}'
  pe=(man.get('ports') or {}).get(key)
  if pe is None:
   results['problems'].append(key+': port entry absent');continue
  cand=load(bundle/'candidates'/cid/f'run{run}.json')
  ev=load(bundle/'iteration2'/'row-evidence'/cid/f'run{run}')
  rowprobs=[]
  for variant in ('buggy','fixed'):
   pp=sc/pe['sidecar_files'][variant]
   rendered=substitute(pp.read_text(),cand['atom'],cand['requires'],cand['ensures'])
   if rendered is None:rowprobs.append(f'{key}/{variant}: substitution failed');continue
   if sha(rendered.encode())!=ev[f'rendered_{variant}_sha256']:rowprobs.append(f'{key}/{variant}: rendered digest mismatch')
   got,z3v=verify(binary,rendered,z3lib)
   if z3v is not None and z3v!=expected_z3:results['z3_unpinned'].append(f'{key}/{variant}: {z3v}')
   expected=ev[f'{variant}_verify_raw']
   if got!=expected:
    dc=diff_class(expected,got);dc.update({'row':key,'variant':variant})
    results['mismatch_details'].append(dc);rowprobs.append(f"{key}/{variant}: transcript mismatch ({dc['class']}: {','.join(dc['differing_keys'])})")
  results['rows']+=1
  if rowprobs:results['problems'].extend(rowprobs)
  else:results['verified']+=1
 results['outcome']='verified' if results['rows'] and results['verified']==results['rows'] and not results['z3_unpinned'] else 'not_established'
 return results

def main():
 p=argparse.ArgumentParser()
 p.add_argument('bundle',type=Path);p.add_argument('sidecar',type=Path);p.add_argument('--output',type=Path)
 a=p.parse_args();r=replay(a.bundle.resolve(),a.sidecar.resolve())
 text=json.dumps(r,indent=1,sort_keys=True)+'\n'
 if a.output:a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(text)
 else:print(text,end='')
 return 0 if r['outcome']=='verified' else 1
if __name__=='__main__':sys.exit(main())
