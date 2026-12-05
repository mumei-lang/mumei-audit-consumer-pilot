#!/usr/bin/env python3
"""Multi-row exact-binary replay coverage driver for iteration-2."""
import argparse
import json
import sys
from pathlib import Path

import replay_iteration2_one_row_canary as one
import validate_iteration2_replay_sidecar as sidecar

SCHEMA='mumei-audit-consumer-pilot.iteration2-multi-row-replay/v0'
def load(p): return json.loads(p.read_text())
def measured_rows(bundle):
 rows=[]
 for p in sorted(Path(bundle).glob('report.*.json')):
  for r in load(p).get('rows',[]):
   k=r.get('cohort_key') or {}
   rows.append((k.get('id'),k.get('run')))
 return sorted(set(rows))
def replay(bundle,sc):
 problems=[]; rows=measured_rows(bundle); sv,code=sidecar.validate(Path(sc))
 if code: problems += ['sidecar: '+p for p in sv['problems']]
 man=load(Path(sc)/'REPLAY_SIDECAR.json') if (Path(sc)/'REPLAY_SIDECAR.json').is_file() else {'ports':[]}
 covered=sorted({(p.get('id'),p.get('run')) for p in man.get('ports',[])})
 missing=[r for r in rows if r not in covered]; extra=[r for r in covered if r not in rows]
 if missing or extra: problems.append(f'coverage: sidecar port coverage mismatch missing={missing} extra={extra} — missing rows are missing_evidence')
 results=[]; failed=[]
 if not problems:
  for defect,run in rows:
   r,c=one.replay(Path(bundle),Path(sc),defect,run); results.append({'id':defect,'run':run,'outcome':r['outcome'],'problems':r['problems']})
   if c: failed.append(f'{defect}/run{run}')
 if failed: problems.append('coverage: row replay failures '+','.join(failed))
 scope=['measured-row sidecar coverage exactness','multi-row exact binary transcript replay','missing input closure fail-closed accounting']
 out={'schema':SCHEMA,'outcome':'verified' if not problems else 'not_established','rows_expected':len(rows),'rows_covered':len(covered),'missing_evidence_rows':[{'id':a,'run':b} for a,b in missing],'row_results':results,'consumer_verified':scope if not problems else [],'consumer_verification_scope':scope,'producer_declared_not_consumer_verified':['verifier correctness/build provenance','semantic adequacy, correctness, approval, resolution, separation, detection, and semantic equivalence'],'problems':problems}
 return out,0 if not problems else 1
def main():
 a=argparse.ArgumentParser(); a.add_argument('bundle',type=Path); a.add_argument('sidecar',type=Path); x=a.parse_args(); r,c=replay(x.bundle,x.sidecar); print(json.dumps(r,indent=2,sort_keys=True)); return c
if __name__=='__main__': sys.exit(main())
