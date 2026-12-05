#!/usr/bin/env python3
"""B5 reviewer-time event validation and closeout pinning."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

EVENT_SCHEMA='mumei-audit-consumer-pilot.reviewer-time-event/v0'
CLOSEOUT_SCHEMA='mumei-audit-consumer-pilot.reviewer-time-closeout/v0'
RESULT_SCHEMA='mumei-audit-consumer-pilot.reviewer-time-validation/v0'
EVENTS={'session_start','section_start','section_end','artifact_capture','friction_observed','session_end'}
ROLES={'human_reviewer','automation','agent_assistant'}
INTERVENTIONS={'none','read_only','manual_edit','manual_override','escalation','abandonment'}
BOUNDARY='reviewer-time process evidence only — never correctness, adequacy, approval, productivity, defect absence, detection, resolution, separation, or semantic-equivalence evidence'
def sha(b):return hashlib.sha256(b).hexdigest()
def parse_line(line,label,problems):
 def hook(ps):
  o={}
  for k,v in ps:
   if k in o:raise ValueError('duplicate key '+k)
   o[k]=v
  return o
 try:return json.loads(line,object_pairs_hook=hook)
 except (json.JSONDecodeError,ValueError) as e:problems.append(label+': invalid strict JSON '+type(e).__name__)
def validate(events_path):
 probs=[]
 if not events_path.is_file():return {'schema':RESULT_SCHEMA,'outcome':'not_established','problems':['events file absent'],'boundary':BOUNDARY},1
 rows=[]
 for n,line in enumerate(events_path.read_text().splitlines(),1):
  x=parse_line(line,f'line {n}',probs)
  if isinstance(x,dict):rows.append(x)
 open_sections=[]
 sections={};frictions=0;starts=ends=0;last=-1
 for i,x in enumerate(rows,1):
  lab=f'line {i}'
  if set(x)!={'schema','session_id','sequence','event','runbook_section','actor_role','elapsed_seconds','intervention','friction_tags','artifact_references','note'}:probs.append(lab+' exact keys violation');continue
  if x['schema']!=EVENT_SCHEMA:probs.append(lab+' schema mismatch')
  if x['event'] not in EVENTS or x['actor_role'] not in ROLES or x['intervention'] not in INTERVENTIONS:probs.append(lab+' vocabulary violation')
  if x['sequence']!=i or not isinstance(x['elapsed_seconds'],(int,float)) or x['elapsed_seconds']<last:probs.append(lab+' sequence/elapsed invariant violation')
  last=x['elapsed_seconds']
  if x['event']=='session_start':starts+=1
  if x['event']=='session_end':ends+=1
  sec=x['runbook_section'];key=(sec,x['actor_role'])
  if x['event']=='section_start':open_sections.append(key)
  if x['event']=='section_end':
   if key not in open_sections:probs.append(lab+' section_end without matching section_start')
   else:open_sections.remove(key);sections[key]=sections.get(key,0)+x['elapsed_seconds']
  if x['event']=='friction_observed':frictions+=1
  if not isinstance(x['friction_tags'],list) or not all(isinstance(y,str) for y in x['friction_tags']):probs.append(lab+' friction_tags malformed')
  if not isinstance(x['artifact_references'],list):probs.append(lab+' artifact_references malformed')
  else:
   for a in x['artifact_references']:
    if not isinstance(a,dict) or set(a)!={'path','sha256'} or not isinstance(a['path'],str) or len(a['sha256'])!=64:probs.append(lab+' artifact reference malformed')
 if starts!=1 or ends!=1 or rows[0]['event']!='session_start' or rows[-1]['event']!='session_end':probs.append('session start/end invariant violation')
 if open_sections:probs.append('unclosed sections present')
 close={'schema':CLOSEOUT_SCHEMA,'events_sha256':sha(events_path.read_bytes()),'events_byte_count':events_path.stat().st_size,'event_count':len(rows),'section_actor_elapsed_seconds':[{'runbook_section':k[0],'actor_role':k[1],'elapsed_seconds':v} for k,v in sorted(sections.items())],'friction_event_count':frictions,'boundary':BOUNDARY}
 out={'schema':RESULT_SCHEMA,'outcome':'verified' if not probs else 'not_established','closeout':close,'problems':probs,'boundary':BOUNDARY}
 return out,0 if not probs else 1
def main():
 p=argparse.ArgumentParser();p.add_argument('events',type=Path);p.add_argument('--closeout',type=Path);a=p.parse_args();r,c=validate(a.events)
 if a.closeout:a.closeout.write_text(json.dumps(r['closeout'],indent=2,sort_keys=True)+'\n')
 print(json.dumps(r,indent=2,sort_keys=True));return c
if __name__=='__main__':sys.exit(main())
