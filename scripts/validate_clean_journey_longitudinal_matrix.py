#!/usr/bin/env python3
"""Fail-closed validation for the T7 clean-journey longitudinal fixture matrix."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.validate_clean_journey_fixture import validate as validate_clean

SCHEMA='mumei-audit-consumer-pilot.clean-journey-longitudinal-matrix/v0'
KEYS={'schema','entries','extension_contract','summary','boundary'}
EKEYS={'execution','ordinal','evidence_root','artifact_index_path','series_role','canonical_fixture_path','key_records','missing_expected_records'}
RKEYS={'path','sha256','byte_count'}
XKEYS={'next_execution','append_only','synthetic_rows_prohibited','sixth_state_before_execution'}
SKEYS={'executions_in_series','canonical_fixture_count','pre_canonical_execution_count','series_complete'}
EXPECTED=['raw/gate-reading-record.json','raw/friction-log.json','raw/review-record.json','raw/verification-run-record.json','raw/suppression-governance.json','raw/reviewer-time-events.jsonl','raw/noise-gate-inputs.json','raw/noise-gate-results.json','raw/capture-log.json','raw/adoption-manifest.json','raw/periodic-lane/run-metadata.json','raw/periodic-lane/freshness-validation.json']
def sha(v):return isinstance(v,str) and len(v)==64 and all(c in '0123456789abcdef' for c in v)
def exact(x,k):return isinstance(x,dict) and set(x)==k
try:
    from scripts.evidence_containment import bundle_entry_gate as _bundle_entry_gate
    from scripts.evidence_containment import pin_read_problems as _pin_read_problems
    from scripts.evidence_containment import strict_relpath as _strict_relpath
except ModuleNotFoundError:  # direct script execution
    from evidence_containment import bundle_entry_gate as _bundle_entry_gate
    from evidence_containment import pin_read_problems as _pin_read_problems
    from evidence_containment import strict_relpath as _strict_relpath
def safe(rel):
    """Canonical containment validation lives in evidence_containment."""
    return _strict_relpath(rel) is not None
def strict_text(text):
 def hook(pairs):
  out={}
  for k,v in pairs:
   if k in out:raise ValueError("duplicate key")
   out[k]=v
  return out
 return json.loads(text,object_pairs_hook=hook)
def validate(repo:Path,path:Path):
 pr=[];d={}
 try:d=strict_text(path.read_text())
 except Exception:pr.append('matrix unreadable')
 if exact(d,KEYS):
  if d['schema']!=SCHEMA:pr.append('schema mismatch')
  rows=d['entries']
  if not isinstance(rows,list) or len(rows)!=5:pr.append('matrix must currently contain exactly five execution rows');rows=[]
  if any(not exact(x,EKEYS) for x in rows):pr.append('entry exact keys violation')
  for pos,x in enumerate(rows,1):
   if x.get('ordinal')!=pos:pr.append(f'{x.get("execution")}: ordinal mismatch')
   root=x.get('evidence_root')
   if not safe(root) or not (repo/root).is_dir():pr.append(f'{x.get("execution")}: unsafe or missing evidence root');continue
   if _bundle_entry_gate(repo/root,f'{x.get("execution")} evidence',pr):continue
   seen=set();missing=[]
   for r in x.get('key_records',[]):
    if not exact(r,RKEYS):pr.append(f'{x.get("execution")}: record exact keys violation');continue
    rel=r['path']
    if not safe(rel):pr.append(f'{x.get("execution")}: unsafe record path');continue
    rp=_pin_read_problems(repo/root,rel)
    if rp:pr.extend(f'{x.get("execution")}: {m}' for m in rp);continue
    p=repo/root/rel
    if not p.is_file():pr.append(f'{x.get("execution")}: indexed record missing bytes');continue
    if hashlib.sha256(p.read_bytes()).hexdigest()!=r['sha256'] or p.stat().st_size!=r['byte_count']:pr.append(f'{x.get("execution")}: record digest mismatch')
    seen.add(rel)
   for rel in EXPECTED:
    if not (repo/root/rel).is_file():missing.append(rel)
    elif rel not in seen:pr.append(f'{x.get("execution")}: present expected record omitted: {rel}')
   if sorted(x.get('missing_expected_records',[]))!=sorted(missing):pr.append(f'{x.get("execution")}: missing record inventory mismatch')
   idx=x.get('artifact_index_path')
   if idx is not None:
    irp=_pin_read_problems(repo/root,idx) if isinstance(idx,str) else [f'{x.get("execution")}: artifact index path is not a string']
    if irp:pr.extend(irp)
    elif not (repo/root/idx).is_file():pr.append(f'{x.get("execution")}: artifact index reference invalid')
  fifth=[x for x in rows if x.get('execution')=='t7-fifth']
  if len(fifth)!=1 or fifth[0].get('series_role')!='canonical_clean_journey_fixture':pr.append('fifth must be the sole canonical fixture row')
  elif fifth[0].get('canonical_fixture_path')!='fixtures/t7-fifth-real-compat/fixture.json':pr.append('canonical fixture path mismatch')
  else:
   cv=validate_clean(repo,repo/fifth[0]['canonical_fixture_path'])
   if cv.get('outcome')!='verified':pr.append('canonical clean-journey fixture validator not verified')
  for x in rows:
   if x.get('execution')!='t7-fifth' and x.get('canonical_fixture_path') is not None:pr.append('pre-canonical row incorrectly linked to canonical fixture')
   if x.get('series_role') not in {'longitudinal_execution_evidence','canonical_clean_journey_fixture'}:pr.append('unknown series role')
  x=d['extension_contract']
  if not exact(x,XKEYS):pr.append('extension contract exact keys violation')
  elif x['next_execution']!='t7-sixth' or x['append_only'] is not True or x['synthetic_rows_prohibited'] is not True or x['sixth_state_before_execution']!='not_established':pr.append('extension contract mismatch')
  s=d['summary']
  if not exact(s,SKEYS):pr.append('summary exact keys violation')
  elif s['executions_in_series']!=5 or s['canonical_fixture_count']!=1 or s['pre_canonical_execution_count']!=4 or s['series_complete']!='not_established':pr.append('summary mismatch')
  if 'not clean journeys' not in d['boundary'] or 'correctness' not in d['boundary']:pr.append('boundary insufficient')
 elif isinstance(d,dict):pr.append('matrix exact keys violation')
 return {'schema':'mumei-audit-consumer-pilot.clean-journey-longitudinal-matrix-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'entries':len(d.get('entries',[])) if isinstance(d,dict) else 0},'boundary':'longitudinal fixture-series structure only; never correctness, adequacy, approval, adoption success, productivity, semantic equivalence, lane reliability, or outcome-quality evidence'}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('path',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.path),sort_keys=True))
if __name__=='__main__':main()
