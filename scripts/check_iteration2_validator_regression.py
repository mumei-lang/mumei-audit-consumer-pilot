#!/usr/bin/env python3
"""Cross-round consumer-validator regression fixture checks."""
import argparse,hashlib,json,os,sys
from pathlib import Path
import evidence_containment as ec
import replay_iteration2_measurement_stage01 as stage01
import replay_iteration2_measurement_stage3 as stage3
import replay_iteration2_measurement_stage5 as stage5


def fixed_tree_root_problems(root,rel):
    """Zero-read closure for a fixed evidence tree root composed by this driver.

    ``pin_read_problems`` cannot close a directory target (its final component
    must be a regular file), so the same closure is composed here for tree
    roots: strict relpath; every component — including the final one — inside
    the trusted root must not be a symlink; the resolved target must stay
    inside the resolved trusted root; an existing target must be a real
    directory. Ordinary absence is NOT contamination: it returns no problems
    and the caller's legacy missing-evidence degradation decides. The driver
    composes fixed evidence paths, so unlike the operator-supplied ``--root``
    the composed tree roots are vendored-evidence surface, never trusted input.
    """
    if ec.strict_relpath(rel) is None:
        return [f"fixed evidence tree root is not a strict contained relpath: {rel!r}"]
    parts=rel.split('/')
    for depth in range(1,len(parts)+1):
        comp=root/'/'.join(parts[:depth])
        if comp.is_symlink():
            return [f"fixed evidence tree root component is a symlink: {'/'.join(parts[:depth])!r}"]
    target=root/rel
    try:
        resolved_root=root.resolve()
        resolved=target.resolve()
    except (OSError,RuntimeError):
        return [f"fixed evidence tree root unresolvable: {rel!r}"]
    if not str(resolved).startswith(str(resolved_root)+'/') and resolved!=resolved_root:
        return [f"fixed evidence tree root escapes the trusted root: {rel!r}"]
    if os.path.lexists(target):
        import stat as _st
        mode=os.lstat(target).st_mode
        if not _st.S_ISDIR(mode):
            return [f"fixed evidence tree root is not a real directory: {rel!r}"]
    return []


def check(root=Path('.'),fixture_path=None):
    fixture_path=fixture_path or root/'tests/fixtures/iteration2-validator-regression-manifest.json'
    problems=[]; rounds={}
    try: fixture=json.loads(fixture_path.read_text())
    except Exception: return {'schema':'mumei-audit-consumer-pilot.iteration2-validator-regression/v0','outcome':'not_established','problems':['fixture unreadable'],'rounds':{}}
    if fixture.get('schema')!='mumei-audit-consumer-pilot.iteration2-validator-regression-fixture/v0': problems.append('fixture schema mismatch')
    for rnd,exp in sorted((fixture.get('rounds') or {}).items()):
        bundle_rel=f'evidence/iteration2-real-bundles/{rnd}'
        bundle=root/bundle_rel
        root_closure=fixed_tree_root_problems(root,bundle_rel)
        if root_closure:
            problems.extend(f'{rnd}: {x}' for x in root_closure)
            rr={'stage1':'not_run','stage3':'not_run','persisted_verified':0}
            if rnd.startswith('round7/'): rr['stage5']='not_run'
            rounds[rnd]=rr
            continue
        overlay_rel=f'{bundle_rel}/consumer_verification'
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
                report_rel='evidence/iteration2-real-bundles/round7/round7-measurement-report.md'
                report_closure=ec.pin_read_problems(root,report_rel)
                if report_closure:
                    problems.extend(f'{rnd}: {x}' for x in report_closure)
                    report_bytes=b''
                    round7_report=root/report_rel
                else:
                    round7_report=root/report_rel
                    report_bytes=round7_report.read_bytes()
                pin_problems=[]
                pin_rel=f'{bundle_rel}/consumer_verification/round3-measurement-report-source.json'
                pin_closure=ec.pin_read_problems(root,pin_rel)
                if pin_closure:
                    pin_problems.extend(pin_closure)
                    pin={}
                else:
                    pin=stage01.parse_file(root/pin_rel,"round7 report source pin",pin_problems) or {}
                if pin_problems: problems.extend(f'{rnd}: {x}' for x in pin_problems)
                if pin.get('file_sha256')!=hashlib.sha256(report_bytes).hexdigest() or pin.get('byte_count')!=len(report_bytes):
                    problems.append(f'{rnd}: round7 shared report pin mismatch')
                if report_closure:
                    # zero-byte hard-stop: the report path failed containment closure
                    # (symlink/FIFO/nonregular/escape), so it must never reach stage5 —
                    # stage5 treats its report argument as trusted input and reads it
                    # unconditionally. The stage is skipped wholesale and the round
                    # degrades through the closure problems already recorded.
                    rr['stage5']='not_run'
                else:
                    s5,c5=stage5.replay_stage5(bundle,round7_report); rr['stage5']=s5.get('outcome')
                    if c5!=0 or s5.get('outcome')!='verified' or s5.get('rows_recomputed')!=exp.get('stage5_rows') or s5.get('refused_rows_checked')!=exp.get('stage5_refused_rows') or s5.get('problems'):
                        problems.append(f'{rnd}: stage5 regression')
            except Exception as e: problems.append(f'{rnd}: stage5 exception {e.__class__.__name__}')
        for name in exp.get('persisted_verified',[]):
            overlay_file_rel=f'{overlay_rel}/{name}'
            closure=ec.pin_read_problems(root,overlay_file_rel) if ec.strict_relpath(name) is not None else ['persisted artifact name is not a strict contained relpath']
            if closure:
                problems.extend(f'{rnd}: {x}' for x in closure); continue
            p=root/overlay_file_rel
            try: doc=json.loads(p.read_text())
            except Exception: problems.append(f'{rnd}: persisted artifact missing/unreadable {name}'); continue
            if doc.get('outcome')!='verified' or doc.get('problems')!=[]: problems.append(f'{rnd}: persisted verified artifact regressed {name}')
            else: rr['persisted_verified']+=1
        rounds[rnd]=rr
    return {'schema':'mumei-audit-consumer-pilot.iteration2-validator-regression/v0','outcome':'verified' if not problems else 'not_established','problems':problems,'rounds':rounds,'boundary':'consumer validator structural regression only; never correctness, adequacy, approval, detection, resolution, separation, semantic equivalence, or measurement outcome truth'}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--root',type=Path,default=Path('.')); a=ap.parse_args(); r=check(a.root); print(json.dumps(r,sort_keys=True)); return 0 if r['outcome']=='verified' else 1
if __name__=='__main__': sys.exit(main())
