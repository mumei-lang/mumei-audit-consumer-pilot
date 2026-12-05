#!/usr/bin/env python3
"""Validate paired executor-environment control summaries fail-closed."""
import argparse
import json
import sys
from pathlib import Path

SCHEMA='mumei-audit-consumer-pilot.executor-environment-control-validation/v0'
BOUNDARY='executor environment sensitivity evidence only — never correctness, adequacy, approval, detection, resolution, separation, or semantic-equivalence evidence'
def load(p):
 try:return json.loads(Path(p).read_text())
 except (OSError,json.JSONDecodeError):return None
def validate(path):
 problems=[];x=load(path)
 if not isinstance(x,dict):return {'schema':SCHEMA,'outcome':'not_established','boundary':BOUNDARY,'problems':['summary bytes absent or invalid']},1
 rows=x.get('rows');details=x.get('details')
 if not isinstance(rows,int) or rows<=0 or not isinstance(details,dict):problems.append('rows/details shape malformed');details={}
 if x.get('pinned_result',{}).get('verified')!=rows or x.get('pinned_result',{}).get('problems')!=[]:problems.append('pinned environment incomplete')
 parseable_divergent=[];pinned_error_rows=[];altered_error_rows=[];version_pairs=set();parseable_rows=set()
 for key,row in details.items() if isinstance(details,dict) else []:
  variants=row.get('variants') if isinstance(row,dict) else None
  if not isinstance(variants,dict) or set(variants)!={'buggy','fixed'}:problems.append(key+': variants incomplete');continue
  row_parseable=True;row_pinned_error=False;row_altered_error=False;row_div=False
  for v in variants.values():
   if not isinstance(v,dict) or v.get('pinned_error') or v.get('altered_error') or not v.get('pinned_z3_version') or not v.get('altered_z3_version'):
    row_parseable=False
    if not isinstance(v,dict) or v.get('pinned_error'):row_pinned_error=True
    if not isinstance(v,dict) or v.get('altered_error'):row_altered_error=True
    continue
   version_pairs.add((v.get('pinned_z3_version'),v.get('altered_z3_version')))
   if v.get('pinned')!=v.get('altered'):row_div=True
  if row_pinned_error:pinned_error_rows.append(key)
  if row_altered_error:altered_error_rows.append(key)
  if row_parseable:parseable_rows.add(key)
  if row_parseable and row_div:parseable_divergent.append(key)
 if not parseable_divergent:problems.append('negative control failed: no parseable altered-environment divergence')
 if not any(p!=a for p,a in version_pairs):problems.append('pinned/altered z3 versions do not differ')
 if pinned_error_rows:problems.append('pinned environment errors present: '+','.join(sorted(pinned_error_rows)))
 if altered_error_rows:problems.append('altered environment errors present: '+','.join(sorted(altered_error_rows)))
 out={'schema':SCHEMA,'outcome':'verified' if not problems else 'not_established','boundary':BOUNDARY,'rows':rows,'parseable_rows':len(parseable_rows),'parseable_divergent_rows':sorted(parseable_divergent),'parseable_divergence_count':len(parseable_divergent),'pinned_error_rows':sorted(pinned_error_rows),'altered_error_rows':sorted(altered_error_rows),'z3_version_pairs':sorted([list(x) for x in version_pairs]),'problems':problems}
 return out,0 if not problems else 1
def main():
 p=argparse.ArgumentParser();p.add_argument('summary');a=p.parse_args();r,c=validate(a.summary);print(json.dumps(r,indent=2,sort_keys=True));return c
if __name__=='__main__':sys.exit(main())
