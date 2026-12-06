#!/usr/bin/env python3
"""Cross-round consumer-validator regression fixture checks."""
import argparse,json,sys
from pathlib import Path
import replay_iteration2_measurement_stage01 as stage01
import replay_iteration2_measurement_stage3 as stage3

def check(root=Path('.'),fixture_path=None):
    fixture_path=fixture_path or root/'tests/fixtures/iteration2-validator-regression-manifest.json'
    problems=[]; rounds={}
    try: fixture=json.loads(fixture_path.read_text())
    except Exception: return {'schema':'mumei-audit-consumer-pilot.iteration2-validator-regression/v0','outcome':'not_established','problems':['fixture unreadable'],'rounds':{}}
    if fixture.get('schema')!='mumei-audit-consumer-pilot.iteration2-validator-regression-fixture/v0': problems.append('fixture schema mismatch')
    for rnd,exp in sorted((fixture.get('rounds') or {}).items()):
        bundle=root/'evidence/iteration2-real-bundles'/rnd
        overlay=bundle/'consumer_verification'
        rr={'stage1':'not_run','stage3':'not_run','persisted_verified':0}
        try:
            s1,c1=stage01.replay_stage1(bundle); rr['stage1']=s1.get('outcome')
            if c1!=0 or s1.get('outcome')!='verified' or s1.get('rows_reapplied')!=exp.get('stage1_rows') or s1.get('rows_matched')!=exp.get('stage1_rows') or s1.get('rows_mismatched')!=0 or s1.get('problems'):
                problems.append(f'{rnd}: stage1 regression')
        except Exception as e: problems.append(f'{rnd}: stage1 exception {e.__class__.__name__}')
        try:
            s3,c3=stage3.replay_stage3(bundle); rr['stage3']=s3.get('outcome')
            if c3!=0 or s3.get('outcome')!='verified' or s3.get('rows_reconstructed')!=exp.get('stage3_rows') or s3.get('reports_reconstructed')!=exp.get('stage3_reports',4) or s3.get('problems'):
                problems.append(f'{rnd}: stage3 regression')
        except Exception as e: problems.append(f'{rnd}: stage3 exception {e.__class__.__name__}')
        for name in exp.get('persisted_verified',[]):
            p=overlay/name
            try: doc=json.loads(p.read_text())
            except Exception: problems.append(f'{rnd}: persisted artifact missing/unreadable {name}'); continue
            if doc.get('outcome')!='verified' or doc.get('problems')!=[]: problems.append(f'{rnd}: persisted verified artifact regressed {name}')
            else: rr['persisted_verified']+=1
        rounds[rnd]=rr
    return {'schema':'mumei-audit-consumer-pilot.iteration2-validator-regression/v0','outcome':'verified' if not problems else 'not_established','problems':problems,'rounds':rounds,'boundary':'consumer validator structural regression only; never correctness, adequacy, approval, detection, resolution, separation, semantic equivalence, or measurement outcome truth'}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--root',type=Path,default=Path('.')); a=ap.parse_args(); r=check(a.root); print(json.dumps(r,sort_keys=True)); return 0 if r['outcome']=='verified' else 1
if __name__=='__main__': sys.exit(main())
