#!/usr/bin/env python3
"""Rehearse consumer machinery against synthetic 15x5 round-6 row shape."""
import argparse,json,sys
from pathlib import Path
import validate_iteration2_replay_sidecar as sidecar
import semantic_copy_tier as semantic

SCHEMA='mumei-audit-consumer-pilot.round6-75row-rehearsal/v0'
BOUNDARY='synthetic structural rehearsal only — never round-6 readiness, correctness, adequacy, approval, detection, resolution, separation, measurement outcome, copy intent, or semantic-equivalence evidence'
CORE=['replay_iteration2_measurement_stage01.py','replay_iteration2_measurement_stage2.py','replay_iteration2_measurement_stage3.py','replay_iteration2_measurement_stage5.py','replay_iteration2_exact_executor.py']

def rehearse(root=Path('evidence/round6-75row-rehearsal')):
 problems=[];checks=[]
 sr,sc=sidecar.validate(root/'sidecar')
 ports=json.loads((root/'sidecar/REPLAY_SIDECAR.json').read_text())['ports']
 keys={(p['id'],p['run']) for p in ports}
 expected={(f'SYN{i:02d}-D01',r) for i in range(1,16) for r in range(1,6)}
 shape_ok=keys==expected and len(keys)==75
 checks.append({'name':'replay-sidecar closure and 75-key shape','outcome':'verified' if sc==0 and shape_ok else 'not_established','rows':len(keys),'problems':sr.get('problems',[])})
 inp=json.loads((root/'semantic-copy/semantic-copy-input.json').read_text())
 mr=semantic.validate(inp,root/'semantic-copy')
 checks.append({'name':'semantic-copy input validation','outcome':mr['outcome'],'rows':len(mr.get('rows',[])),'problems':mr.get('problems',[])})
 hard=[]
 for name in CORE:
  text=(Path('scripts')/name).read_text()
  if 'range(1, 4)' in text or 'range(1,4)' in text or 'run <= 3' in text:hard.append(name)
 checks.append({'name':'central three-run cap source audit','outcome':'verified' if not hard else 'not_established','rows':None,'problems':hard})
 gaps=[
  'exact executor replay not executable: fixture pins synthetic executor bytes rather than a real verifier closure and has no row-evidence transcripts',
  'generation/measurement acceptance recheck not executable: no complete 75-row synthetic iteration-2 bundle exists',
  'stage1/stage2/stage3/stage5 replay not executable: report/artifact closure for a full 75-row synthetic bundle is absent',
  'semantic-copy consumer profile remains diverged from producer #696 v0 semantics and must be resolved before round-6 measurement',
  'historical cross-round regression fixtures remain 3-run shaped and cannot prove 75-row outcome preservation'
 ]
 for name in ['exact executor replay','generation/measurement acceptance recheck','stage1/stage2/stage3/stage5 replay']:
  checks.append({'name':name,'outcome':'not_established','rows':None,'problems':[x for x in gaps if name.split()[0] in x or name in x]})
 overall='partial_rehearsal_gaps_present' if gaps or any(c['outcome']!='verified' for c in checks) else 'verified'
 return {'schema':SCHEMA,'outcome':overall,'synthetic_rows':75,'synthetic_shape':'15 ids x 5 runs','checks':checks,'gaps':gaps,'boundary':BOUNDARY}

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path);a=ap.parse_args();r=rehearse();text=json.dumps(r,indent=2,sort_keys=True)+'\n'
 if a.output:a.output.write_text(text)
 else:print(text,end='')
 return 0 if r['outcome']=='verified' else 1
if __name__=='__main__':sys.exit(main())
