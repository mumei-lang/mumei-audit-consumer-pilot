#!/usr/bin/env python3
"""Cross-round consumer-validator regression fixture checks."""
import argparse,hashlib,json,sys
from pathlib import Path
import evidence_containment as ec
import replay_iteration2_measurement_stage01 as stage01
import replay_iteration2_measurement_stage3 as stage3
import replay_iteration2_measurement_stage5 as stage5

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
        if rnd.startswith('round7/'): rr['stage5']='not_run'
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
        if rnd.startswith('round7/'):
            try:
                round7_root=root/'evidence/iteration2-real-bundles/round7'
                report_closure=ec.pin_read_problems(round7_root,'round7-measurement-report.md')
                if report_closure:
                    problems.extend(f'{rnd}: {x}' for x in report_closure)
                    report_bytes=b''
                    round7_report=round7_root/'round7-measurement-report.md'
                else:
                    round7_report=round7_root/'round7-measurement-report.md'
                    report_bytes=round7_report.read_bytes()
                pin_problems=[]
                pin=stage01.parse_guarded(bundle,"consumer_verification/round3-measurement-report-source.json","round7 report source pin",pin_problems) or {}
                if pin_problems: problems.extend(f'{rnd}: {x}' for x in pin_problems)
                if pin.get('file_sha256')!=hashlib.sha256(report_bytes).hexdigest() or pin.get('byte_count')!=len(report_bytes):
                    problems.append(f'{rnd}: round7 shared report pin mismatch')
                s5,c5=stage5.replay_stage5(bundle,round7_report); rr['stage5']=s5.get('outcome')
                if c5!=0 or s5.get('outcome')!='verified' or s5.get('rows_recomputed')!=exp.get('stage5_rows') or s5.get('refused_rows_checked')!=exp.get('stage5_refused_rows') or s5.get('problems'):
                    problems.append(f'{rnd}: stage5 regression')
            except Exception as e: problems.append(f'{rnd}: stage5 exception {e.__class__.__name__}')
        for name in exp.get('persisted_verified',[]):
            closure=ec.pin_read_problems(overlay,name) if ec.strict_relpath(name) is not None else ['persisted artifact name is not a strict contained relpath']
            if closure:
                problems.extend(f'{rnd}: {x}' for x in closure); continue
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
