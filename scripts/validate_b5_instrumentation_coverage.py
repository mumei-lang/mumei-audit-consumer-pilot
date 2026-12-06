#!/usr/bin/env python3
"""Fail-closed validation for B5 instrumentation pipeline coverage inventory."""
import argparse,json
from pathlib import Path
SCHEMA='mumei-audit-consumer-pilot.b5-instrumentation-coverage/v0'
KEYS={'schema','span_inventory','coverage_summary','boundary'}
SKEYS={'span','consumer_pipeline_stage','event_emission','evidence_reference','honest_gap_reason'}
CKEYS={'spans_total','consumer_owned_instrumented','producer_or_preconsumer_uninstrumented','full_pipeline_coverage'}
SPANS={'freeze/pre-registration','generation/batching intake','model invocation','candidate persistence','verification/measurement','vacuity/retention/sidecar packaging','report composition','consumer re-check','supersession/correction'}
def strict_text(text):
 def hook(pairs):
  out={}
  for k,v in pairs:
   if k in out:raise ValueError("duplicate key")
   out[k]=v
  return out
 return json.loads(text,object_pairs_hook=hook)
def validate(path:Path):
 pr=[];repo=path.parent.parent.parent;d={}
 try:d=strict_text(path.read_text())
 except Exception:pr.append('coverage artifact unreadable')
 if isinstance(d,dict) and set(d)==KEYS:
  if d['schema']!=SCHEMA:pr.append('schema mismatch')
  rows=d['span_inventory']
  if not isinstance(rows,list):pr.append('span_inventory list required');rows=[]
  if {x.get('span') for x in rows if isinstance(x,dict)}!=SPANS:pr.append('span inventory must cover the instrumentation span vocabulary exactly')
  if any(not isinstance(x,dict) or set(x)!=SKEYS for x in rows):pr.append('span entry exact keys violation')
  for i,x in enumerate(rows):
   if x.get('event_emission') not in {'instrumented','not_instrumented'}:pr.append(f'span[{i}] unknown event emission state')
   ref=x.get('evidence_reference')
   if ref is not None and (not isinstance(ref,str) or Path(ref).is_absolute() or '..' in Path(ref).parts):pr.append(f'span[{i}] unsafe evidence reference')
  consumer=[x for x in rows if x.get('span')=='consumer re-check']
  if len(consumer)!=1 or consumer[0].get('event_emission')!='instrumented':pr.append('consumer re-check must be the sole currently instrumented span')
  src=repo/'scripts/replay_iteration2_measurement_stage01.py'
  try:s=src.read_text()
  except Exception:s='';pr.append('consumer re-check implementation unreadable')
  if 'instrumentation_events.append_event' not in s or '"consumer re-check"' not in s:pr.append('consumer re-check emission not found in replay pipeline')
  for x in rows:
   if x.get('event_emission')=='instrumented' and x.get('span')!='consumer re-check':pr.append('unimplemented span incorrectly marked instrumented')
   if x.get('event_emission')=='not_instrumented' and not x.get('honest_gap_reason'):pr.append('uninstrumented span missing honest gap reason')
  c=d['coverage_summary']
  if set(c)!=CKEYS:pr.append('coverage summary exact keys violation')
  else:
   if c['spans_total']!=len(SPANS):pr.append('span total mismatch')
   if c['consumer_owned_instrumented']!=1 or c['producer_or_preconsumer_uninstrumented']!=len(SPANS)-1:pr.append('coverage counts mismatch')
   if c['full_pipeline_coverage']!='not_established':pr.append('full pipeline coverage must remain explicit not_established')
  if 'not_established' not in d['boundary'] or 'correctness' not in d['boundary']:pr.append('boundary insufficient')
 elif isinstance(d,dict):pr.append('coverage artifact exact keys violation')
 return {'schema':'mumei-audit-consumer-pilot.b5-instrumentation-coverage-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'spans':len(d.get('span_inventory',[])) if isinstance(d,dict) else 0},'boundary':'instrumentation coverage inventory only; never correctness, adequacy, approval, measurement quality, semantic equivalence, productivity, or outcome-quality evidence'}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('path',type=Path);print(json.dumps(validate(ap.parse_args().path),sort_keys=True))
if __name__=='__main__':main()
