#!/usr/bin/env python3
"""Reconstruct round-1/2 port-byte partial diagnostic sidecars, explicitly not original replay."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

SCHEMA='mumei-audit-consumer-pilot.iteration2-partial-diagnostic-sidecar/v0'
BOUNDARY='compatibility-reconstructed partial diagnostic evidence only — never original exact replay, correctness, adequacy, approval, detection, resolution, separation, or semantic-equivalence evidence'

def sha(b):return hashlib.sha256(b).hexdigest()
def load(p):return json.loads(p.read_text())

def reconstruct(round_root,producer_root,outdir):
 if outdir.exists():shutil.rmtree(outdir)
 outdir.mkdir(parents=True)
 base=load(round_root/'artifacts/baseline_iteration1.json')
 pins=(base.get('pins') or {}).get('ports') or {}
 if not pins:raise ValueError('no historical port pins')
 rows=[];files=[];missing=[];mismatch=[];unique=set()
 for key,pin in sorted(pins.items()):
  relport=pin.get('port_path')
  if not isinstance(relport,str) or relport.startswith('/') or '..' in relport:raise ValueError('bad port path '+key)
  entry={'row':key,'port_path':relport,'variants':{},'status':'pending'}
  for variant in ('buggy','fixed'):
   src=producer_root/relport/(variant+'.mm')
   rel=Path('ports')/key.split('/run')[0]/(variant+'.mm')
   dst=outdir/rel
   if not src.is_file():missing.append(key+'/'+variant);entry['status']='missing_source_bytes';continue
   data=src.read_bytes();digest=sha(data);expected=pin.get(variant+'_mm_sha256')
   if digest!=expected:
    mismatch.append(key+'/'+variant);entry['status']='digest_mismatch';continue
   dst.parent.mkdir(parents=True,exist_ok=True)
   if not dst.exists():
    dst.write_bytes(data);files.append({'path':str(rel),'sha256':digest,'byte_count':len(data)})
   unique.add(str(rel));entry['variants'][variant]={'path':str(rel),'sha256':digest,'byte_count':len(data),'digest_matches_historical_pin':True}
  if entry['status']=='pending' and len(entry['variants'])==2:entry['status']='digest_verified'
  rows.append(entry)
 executor_pin=(base.get('pins') or {}).get('mumei_binary')
 closure={
  'executor_bytes':{'status':'not_included','reason':'round-1 pinned executor bytes unavailable' if executor_pin else 'round-2 has no historical executor pin','historical_pin':executor_pin},
  'z3_runtime_bytes':{'status':'not_included','reason':'no historical z3 runtime byte/digest pin in round-1/2 bundle'},
  'vacuity_witness_raw_values':{'status':'not_included','reason':'raw witness values absent from round-1/2 evidence; pass/fail outcomes cannot reconstruct them'},
  'invocation_contract':{'status':'not_established','reason':'no complete historical invocation/environment contract in round-1/2 bundle'},
 }
 ok=not missing and not mismatch
 doc={'schema':SCHEMA,'boundary':BOUNDARY,'reconstruction_class':'compatibility_reconstructed','original_exact_replay':False,'execution_performed':False,'source_round_bundle':str(round_root),'producer_checkout_used_for_port_bytes':str(producer_root),'port_rows_total':len(pins),'port_rows_digest_verified':sum(x['status']=='digest_verified' for x in rows),'unique_port_files':len(unique),'missing_source_bytes':missing,'digest_mismatches':mismatch,'runtime_closure':closure,'rows':rows,'file_inventory':sorted(files,key=lambda x:x['path']),'outcome':'compatibility_reconstructed' if ok else 'not_established'}
 (outdir/'partial-diagnostic-manifest.json').write_text(json.dumps(doc,indent=2,sort_keys=True)+'\n')
 return doc

def main():
 p=argparse.ArgumentParser()
 p.add_argument('round_root',type=Path);p.add_argument('producer_root',type=Path);p.add_argument('output_dir',type=Path)
 a=p.parse_args();d=reconstruct(a.round_root.resolve(),a.producer_root.resolve(),a.output_dir.resolve())
 print(json.dumps({'outcome':d['outcome'],'rows':d['port_rows_digest_verified'],'total':d['port_rows_total'],'files':len(d['file_inventory'])},sort_keys=True))
 return 0 if d['outcome']=='compatibility_reconstructed' else 1
if __name__=='__main__':
 try:sys.exit(main())
 except (ValueError,OSError,json.JSONDecodeError) as e:print('partial diagnostic reconstruction failed: '+str(e),file=sys.stderr);sys.exit(2)
