#!/usr/bin/env python3
"""Build deterministic synthetic 15x5 round-6-shape rehearsal fixtures."""
import hashlib,json,shutil
from pathlib import Path

IDS=[f'SYN{i:02d}-D01' for i in range(1,16)]
ROOT=Path('evidence/round6-75row-rehearsal')

def pin_file(root,rel,data):
 p=root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);b=p.read_bytes()
 return {'path':rel,'sha256':hashlib.sha256(b).hexdigest(),'byte_count':len(b)}

def build(root=ROOT):
 shutil.rmtree(root,ignore_errors=True);sidecar=root/'sidecar';semantic=root/'semantic-copy'
 executor=pin_file(sidecar,'executor/mumei',b'synthetic executor bytes\n')
 ports=[]
 for cid in IDS:
  for run in range(1,6):
   buggy=pin_file(sidecar,f'ports/{cid}/run{run}/buggy.mm',f'atom x() ensures: true; body: () // {cid} run{run}\n'.encode())
   fixed=pin_file(sidecar,f'ports/{cid}/run{run}/fixed.mm',f'atom x() ensures: true; body: () // fixed {cid} run{run}\n'.encode())
   ports.append({'id':cid,'run':run,'buggy':buggy,'fixed':fixed})
 wman=pin_file(sidecar,'witnesses/manifest.json',b'{}\n')
 wentries=[{'defect_id':cid,**pin_file(sidecar,f'witnesses/{cid}.json',b'{"witnesses":[]}\n')} for cid in IDS]
 doc={'schema':'mumei-audit-consumer-pilot.iteration2-replay-sidecar/v0','target_bundle':{'path':'synthetic-round6-75row-bundle.tar.gz','plan_digest':'0'*64,'producer_revision':'0'*40},'executor':{'path':executor['path'],'sha256':executor['sha256'],'byte_count':executor['byte_count'],'binary_version':'synthetic','source_commit':'0'*40},'ports':ports,'witnesses':{'manifest':wman,'entries':wentries},'invocation':{'input_filename':'case.mm','command':['verify','--json','case.mm'],'timeout_seconds':120,'working_directory':'consumer-created-empty-temporary-directory','stdout_format':'mumei-verify-json-v0'},'platform':{'os':'linux','arch':'x86_64','environment':'clean-allowlist','network':'disabled','filesystem_writes':'temporary-output-root-only'}}
 (sidecar/'REPLAY_SIDECAR.json').write_text(json.dumps(doc,sort_keys=True,indent=2)+'\n')
 # semantic-copy rows: four deterministic tier shapes cycled across all 75 rows
 base_exact=pin_file(semantic,'artifacts/base-exact.txt',b'x >= 0')
 cand_exact=pin_file(semantic,'artifacts/cand-exact.txt',b'x >= 0')
 base_norm=pin_file(semantic,'artifacts/base-norm.txt',b'x>=0')
 cand_norm=pin_file(semantic,'artifacts/cand-norm.txt',b'x  >=  0')
 base_other=pin_file(semantic,'artifacts/base-other.txt',b'zz zz')
 cand_shape=pin_file(semantic,'artifacts/cand-shape.txt',b'x+y')
 exemplar_shape=pin_file(semantic,'artifacts/exemplar-shape.txt',b'a+b')
 cand_other=pin_file(semantic,'artifacts/cand-other.txt',b'x>y')
 rows=[]
 for n,cid in enumerate(IDS):
  for run in range(1,6):
   mode=(run-1)%4
   if mode==0: ca,ba,ex,t=cand_exact,base_exact,None,'baseline-copy-byte-identical'
   elif mode==1: ca,ba,ex,t=cand_norm,base_norm,None,'baseline-copy-normalized'
   elif mode==2: ca,ba,ex,t=cand_shape,base_other,exemplar_shape,'exemplar-copy-shaped'
   else: ca,ba,ex,t=cand_other,base_other,None,'other'
   rows.append({'row_id':f'{cid}/run{run}','candidate':ca,'baseline':ba,'exemplar':ex,'producer_tier':t,'direct_copy_prohibited':False,'measured':True})
 (semantic/'semantic-copy-input.json').write_text(json.dumps({'schema':'mumei-audit-consumer-pilot.semantic-copy-input/v0','rows':rows},sort_keys=True,indent=2)+'\n')
 return root

if __name__=='__main__':build()
