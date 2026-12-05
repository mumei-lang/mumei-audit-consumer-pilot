#!/usr/bin/env python3
"""Stage-5 consistency replay for the round-3 composed measurement report."""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

import recheck_iteration2_v2_evidence as base
import replay_iteration2_measurement_stage01 as stage01

SCHEMA='mumei-audit-consumer-pilot.iteration2-measurement-replay-stage5/v0'
BOUNDARY='stage5 composed-report consistency only — markdown distribution/retention/refusal statements mechanically recomputed from digest-pinned report rows; producer prose/source declarations are never correctness, adequacy, approval, detection, resolution, separation, or semantic-equivalence evidence'
CLASSES=['correct_behavior_retained','false_acceptance_resolution','not_resolved','not_established','regression']

def parse_distribution(text):
    rows={}
    for line in text.splitlines():
        if not line.startswith('|') or '---' in line or 'cohort' in line: continue
        cells=[x.strip() for x in line.strip('|').split('|')]
        if len(cells)!=8 or cells[0] not in set(base.COHORT_NAMES)|{'total'}: continue
        parsed=[]
        for cell in cells[1:]:
            m=re.match(r'^(\d+)(?:\s|$)',cell.replace('**',''))
            if not m: raise ValueError(f'unparseable numeric cell {cell!r}')
            ids=set()
            for a,runs in re.findall(r'\b([A-Z]{2,3}\d{2}-D\d{2}) run([0-9/]+)',cell):
                ids.update(f'{a}/run{n}' for n in runs.split('/'))
            parsed.append((int(m.group(1)),ids))
        rows[cells[0]]=parsed
    return rows

def replay_stage5(bundle:Path,report:Path):
    problems=[]; stage01.load_plan(bundle,problems); _reports,rows=stage01.load_reports(bundle,problems)
    try:
        data=report.read_bytes()
    except OSError as e:
        problems.append(f'round3 report copy unreadable: {e.__class__.__name__}')
        data=b''
    source_path=bundle/'consumer_verification'/'round3-measurement-report-source.json'
    try:
        source_bytes=source_path.read_bytes()
    except OSError as e:
        problems.append(f'report source pin unreadable: {e.__class__.__name__}')
        source_bytes=b'{}'
    doc=base.parse_strict(source_bytes,'report source pin',problems)
    if not isinstance(doc,dict):
        problems.append('report source pin: object required')
        doc={}
    if base.sha256_bytes(data)!=doc.get('file_sha256') or len(data)!=doc.get('byte_count'): problems.append('round3 report copy digest/byte-count mismatch')
    try:
        text=data.decode()
    except UnicodeDecodeError:
        problems.append('round3 report copy is not valid UTF-8')
        text=''
    try: dist=parse_distribution(text)
    except ValueError as e: problems.append(str(e)); dist={}
    by_cohort={c:[r for _n,_i,cc,r in rows if cc==c] for c in base.COHORT_NAMES}
    for cohort in list(base.COHORT_NAMES)+['total']:
        if cohort not in dist: problems.append(f'distribution row missing: {cohort}'); continue
    for i,cohort in enumerate(base.COHORT_NAMES):
        rr=by_cohort[cohort]; counts=Counter(r.get('classification') for r in rr); got=dist.get(cohort,[])
        if not got: continue
        if got[0][0]!=len(rr): problems.append(f'{cohort}: rows measured mismatch')
        for j,cls in enumerate(CLASSES,1):
            if got[j][0]!=counts.get(cls,0): problems.append(f'{cohort}: {cls} count mismatch')
            actual={stage01.row_key(r) for r in rr if r.get('classification')==cls}
            if got[j][1] and got[j][1]!=actual: problems.append(f'{cohort}: {cls} row identifiers mismatch')
        rp=bundle/f'report.{cohort}.json'
        if rp.is_file():
            refused=sorted((json.loads(rp.read_text()).get('aggregation') or {}).get('generation_refused') or [])
        else:
            plan=(stage01.load_plan(bundle,problems) or (None,None))[0] or {}
            keys={(k.get('id'),k.get('run')) for k in ((plan.get('cohorts') or {}).get(cohort) or {}).get('keys') or []}
            allref=set((plan.get('candidate_generation') or {}).get('refused_rows') or [])
            refused=sorted(r for r in allref if tuple(r.split('/run')[0:1]+[int(r.split('/run')[1])]) in keys) if keys else sorted(allref) if cohort else []
            refused=sorted(r for r in allref if (r.split('/run')[0],int(r.split('/run')[1])) in keys)
        if got[6][0]!=len(refused): problems.append(f'{cohort}: generation_refused count mismatch')
    if 'total' in dist:
        total=dist['total']
        for idx in range(7):
            if total[idx][0]!=sum(dist[c][idx][0] for c in base.COHORT_NAMES if c in dist): problems.append(f'total column {idx} does not recompute')
    m=re.search(r'Refused rows:\s*(.*?)\s+— all verbatim-FAIL',text,re.DOTALL)
    stated=set()
    if m:
        for a,runs in re.findall(r'\b([A-Z]{2,3}\d{2}-D\d{2})\s+run([0-9]+(?:/[0-9]+)*)',m.group(1)):
            for n in runs.split('/'): stated.add(f'{a}/run{n}')
    actual_refused=set()
    plan2=(stage01.load_plan(bundle,problems) or (None,None))[0] or {}
    actual_refused=set((plan2.get('candidate_generation') or {}).get('refused_rows') or [])
    if not actual_refused:
        for c in base.COHORT_NAMES:
            rp=bundle/f'report.{c}.json'
            if rp.is_file(): actual_refused.update((json.loads(rp.read_text()).get('aggregation') or {}).get('generation_refused') or [])
    if stated!=actual_refused: problems.append('refused row prose identifiers mismatch')
    wm=re.search(r'retained (\d+) / excluded (\d+).*? unknown (\d+)',text,re.DOTALL)
    if wm:
        counts=Counter((r.get('baseline_witness_retention') or {}).get('verdict') for _n,_i,_c,r in rows)
        if (int(wm.group(1)),int(wm.group(2)),int(wm.group(3)))!=(counts['retained'],counts['excluded'],counts['unknown']): problems.append('witness retention prose counts mismatch')
    else: problems.append('witness retention prose counts absent')
    result={'schema':SCHEMA,'outcome':'verified' if not problems else 'not_established','boundary':BOUNDARY,'rows_recomputed':len(rows),'distribution_rows_checked':len(dist),'refused_rows_checked':len(actual_refused),'consumer_verification_scope':['markdown distribution table row counts and identifiers','total row arithmetic','refused-row prose identifiers','witness-retention prose counts'],'producer_declared_not_consumer_verified':['report prose interpretation and source revision truth','correctness/adequacy/approval/detection/resolution/separation/semantic equivalence'],'problems':problems}
    return result,0 if not problems else 1

def main():
 p=argparse.ArgumentParser();p.add_argument('--bundle',type=Path,required=True);p.add_argument('--report',type=Path,required=True);p.add_argument('--output',type=Path);a=p.parse_args();r,c=replay_stage5(a.bundle,a.report);t=json.dumps(r,ensure_ascii=False,indent=2,sort_keys=True)+'\n';(a.output.write_text(t) if a.output else print(t,end=''));return c
if __name__=='__main__':sys.exit(main())
