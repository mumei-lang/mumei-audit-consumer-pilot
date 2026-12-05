#!/usr/bin/env python3
"""Run paired pinned/altered-z3 executor environment control for iteration-2 rows."""
import argparse
import concurrent.futures
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA='mumei-audit-consumer-pilot.executor-environment-control-run/v0'
BOUNDARY='executor environment sensitivity evidence only — live pinned/altered transcript comparison; never correctness, adequacy, approval, detection, resolution, separation, or semantic-equivalence evidence'
def sha(b):return hashlib.sha256(b).hexdigest()
def load(p):return json.loads(Path(p).read_text())
def substitute(text,atom,req,ens):
 m=re.search(rf'^(?:trusted\s+)?atom\s+{re.escape(atom)}\s*\(',text,re.MULTILINE)
 if not m:return None
 b=text.find('body:',m.start());header=text[m.start():b]
 rm=re.search(r'^([ \t]*requires:[ \t]*)([\s\S]*?);[ \t]*(?=\n)',header,re.MULTILINE)
 em=re.search(r'^([ \t]*ensures:[ \t]*)([\s\S]*?);[ \t]*(?=\n)',header,re.MULTILINE)
 if b<0 or not rm or not em or rm.end(2)>em.start(2):return None
 nh=header[:rm.start(2)]+req+header[rm.end(2):em.start(2)]+ens+header[em.end(2):]
 return text[:m.start()]+nh+text[b:]
def verify(binary,text,z3lib):
 with tempfile.TemporaryDirectory(prefix='it2-env-control-') as td:
  p=Path(td)/'case.mm';p.write_text(text)
  env={'PATH':'/usr/bin:/bin'}
  if z3lib is not None:env['LD_LIBRARY_PATH']=str(z3lib)
  try:proc=subprocess.run([str(binary),'verify','--json','case.mm'],check=False,cwd=td,capture_output=True,text=True,timeout=120,env=env)
  except (OSError,subprocess.TimeoutExpired) as e:return {'outcome':'inconclusive','status':'environment failure: '+type(e).__name__,'diagnostics':[],'budget_seconds':120},None,'environment_error'
  try:doc=json.loads(proc.stdout[proc.stdout.index('{'):]) if '{' in proc.stdout else None
  except json.JSONDecodeError:doc=None
  diags=[] if not isinstance(doc,dict) else [{'atom':d.get('atom',''),'code':d.get('code',''),'message':str(d.get('message',''))[:300]} for d in doc.get('diagnostics',[]) if d.get('severity','error')=='error']
  status=str((doc or {}).get('status',''));z3v=(doc or {}).get('z3_version')
  if status=='success' and proc.returncode==0:outcome='proven'
  elif status=='failed' and diags:outcome='refuted'
  else:outcome='inconclusive'
  out={'outcome':outcome,'status':status,'diagnostics':diags,'budget_seconds':120}
  if outcome=='inconclusive':out['failure_kind']='environment_failure' if (doc or {}).get('infra_errors') else 'inconclusive'
  return out,z3v,None if isinstance(doc,dict) else 'unparseable_output'
def one_row(args):
 row,man,bundle,producer,binary,pinlib,altlib=args
 cid=row['cohort_key']['id'];run=row['cohort_key']['run'];key=f'{cid}/run{run}';pe=(man.get('ports') or {}).get(key)
 if not pe:return key,{'error':'port entry absent'}
 try:
  cp=bundle/'candidates'/cid/f'run{run}.json';cb=cp.read_bytes();cand=json.loads(cb)
  if sha(cb)!=row.get('candidate_artifact',{}).get('sha256'):return key,{'error':'candidate digest mismatch'}
 except (OSError,json.JSONDecodeError):return key,{'error':'candidate bytes absent or invalid'}
 try:evidence=load(bundle/'iteration2'/'row-evidence'/cid/f'run{run}')
 except (OSError,json.JSONDecodeError):return key,{'error':'row evidence bytes absent or invalid'}
 out={'variants':{},'pinned_complete':True,'altered_exact_match':True,'problems':[]}
 for variant in ('buggy','fixed'):
  port=producer/pe['port_path_in_producer_repo']/(variant+'.mm')
  if not port.is_file() or sha(port.read_bytes())!=pe.get(variant+'_mm_sha256'):
   out['pinned_complete']=False;out['altered_exact_match']=False;out['problems'].append(variant+': pinned port bytes absent/digest mismatch');continue
  rendered=substitute(port.read_text(),cand['atom'],cand['requires'],cand['ensures'])
  if rendered is None:
   out['pinned_complete']=False;out['altered_exact_match']=False;out['problems'].append(variant+': substitution failed');continue
  if sha(rendered.encode())!=evidence.get(f'rendered_{variant}_sha256'):
   out['pinned_complete']=False;out['altered_exact_match']=False;out['problems'].append(variant+': rendered input digest mismatch');continue
  p,pz,peerr=verify(binary,rendered,pinlib);a,az,aeerr=verify(binary,rendered,altlib)
  rec={'pinned':p,'pinned_z3_version':pz,'altered':a,'altered_z3_version':az}
  if peerr:rec['pinned_error']=peerr
  if aeerr:rec['altered_error']=aeerr
  out['variants'][variant]=rec
  if peerr or pz!='4.14.1.0':out['pinned_complete']=False;out['problems'].append(variant+': pinned environment did not produce parseable z3-pinned output')
  if p!=a:
   out['altered_exact_match']=False;out['problems'].append(variant+': altered-environment transcript divergence')
 return key,out
def run(bundle,manifest,producer,binary,pinlib,altlib,outdir):
 man=load(manifest)
 eb=binary.read_bytes();ez=sha(eb)
 if ez!=man.get('executor',{}).get('sha256') or len(eb)!=man.get('executor',{}).get('byte_count'):
  raise ValueError('executor bytes do not match sidecar manifest digest/byte_count')
 pzb=(pinlib/'libz3.so.4').read_bytes();pzsha=sha(pzb)
 expected_z3=man.get('z3_runtime',{}).get('files',{}).get('libz3.so.4',{})
 if pzsha!=expected_z3.get('sha256') or len(pzb)!=expected_z3.get('bytes'):
  raise ValueError('pinned z3 bytes do not match sidecar manifest digest/byte_count')
 rows=[]
 for c in ('training','confirmatory','held_out','auxiliary'):rows.extend(load(bundle/f'report.{c}.json')['rows'])
 jobs=[(r,man,bundle,producer,binary,pinlib,altlib) for r in rows]
 details={}
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
  for key,res in ex.map(one_row,jobs):details[key]=res
 pinned_rows=sum(1 for x in details.values() if x.get('pinned_complete'))
 altered_matches=sum(1 for x in details.values() if x.get('altered_exact_match') and 'error' not in x)
 divergent=sorted(k for k,x in details.items() if not x.get('altered_exact_match') or 'error' in x)
 pinned={'rows':len(rows),'verified':pinned_rows,'problems':sorted(k+': pinned environment incomplete' for k,x in details.items() if not x.get('pinned_complete'))}
 altered={'rows':len(rows),'verified':altered_matches,'problems':[k+': divergence or input error' for k in divergent]}
 altered_meta={'exact_match_rows':altered_matches}
 if altlib is not None:altered_meta['z3_sha256']=sha((altlib/'libz3.so.4').read_bytes())
 else:
  altered_meta['ld_library_path_unset']=True
  fallback=Path('/lib/x86_64-linux-gnu/libz3.so.4')
  if fallback.is_file():altered_meta['system_libz3_so4_sha256']=sha(fallback.read_bytes());altered_meta['system_libz3_so4_path']=str(fallback)
 summary={'schema':SCHEMA,'boundary':BOUNDARY,'rows':len(rows),'pinned_environment':{'z3_sha256':sha((pinlib/'libz3.so.4').read_bytes()),'complete_rows':pinned_rows},'altered_environment':altered_meta,'divergent_rows':divergent,'pinned_result':pinned,'altered_result':altered,'details':details}
 outdir.mkdir(parents=True,exist_ok=True);(outdir/'environment-control-summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n');(outdir/'pinned-live-result.json').write_text(json.dumps(pinned,indent=2,sort_keys=True)+'\n');(outdir/'altered-live-result.json').write_text(json.dumps(altered,indent=2,sort_keys=True)+'\n')
 return summary
def main():
 p=argparse.ArgumentParser();p.add_argument('--bundle',type=Path,required=True);p.add_argument('--sidecar-manifest',type=Path,required=True);p.add_argument('--producer-root',type=Path,required=True);p.add_argument('--executor',type=Path,required=True);p.add_argument('--pinned-z3-dir',type=Path,required=True);p.add_argument('--altered-z3-dir',type=Path);p.add_argument('--altered-unset-ld',action='store_true');p.add_argument('--output-dir',type=Path,required=True);a=p.parse_args()
 if (a.altered_z3_dir is None)==(not a.altered_unset_ld):p.error('exactly one of --altered-z3-dir or --altered-unset-ld is required')
 r=run(a.bundle,a.sidecar_manifest,a.producer_root,a.executor,a.pinned_z3_dir,a.altered_z3_dir,a.output_dir);print(json.dumps({k:r[k] for k in ('rows','divergent_rows','pinned_result','altered_result')},indent=2,sort_keys=True));return 0 if r['divergent_rows'] else 1
if __name__=='__main__':sys.exit(main())
