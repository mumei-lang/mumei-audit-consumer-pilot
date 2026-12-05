#!/usr/bin/env python3
"""Trigger periodic freshness using workflow_dispatch, with a transparent nonce-PR fallback."""
import argparse,json,subprocess,sys,time
from pathlib import Path

WORKFLOW='mumei-post-adoption-periodic.yml'
TRIGGER_PATH=Path('.mumei/periodic-freshness-trigger.json')

def dispatch():
 p=subprocess.run(['gh','workflow','run',WORKFLOW,'--ref','main'],capture_output=True,text=True)
 return p.returncode,p.stdout,p.stderr

def write_nonce(trigger_path=TRIGGER_PATH):
 trigger_path.parent.mkdir(parents=True,exist_ok=True)
 doc={'schema':'mumei-audit-consumer-pilot.periodic-freshness-trigger/v0','nonce':str(time.time_ns()),'purpose':'transparent push-trigger fallback when workflow_dispatch is forbidden; never measurement or correctness evidence'}
 trigger_path.write_text(json.dumps(doc,sort_keys=True)+'\n')
 return doc

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--write-fallback-trigger',action='store_true');a=ap.parse_args()
 code,out,err=dispatch()
 if code==0:
  print(json.dumps({'trigger':'workflow_dispatch','fallback_needed':False},sort_keys=True));return 0
 forbidden='403' in err or 'HTTP 403' in err or 'Resource not accessible' in err
 result={'trigger':'workflow_dispatch_failed','fallback_needed':forbidden,'permission_error_detected':forbidden,'fallback':'commit a nonce change to .mumei/periodic-freshness-trigger.json through the normal reviewed PR path, which triggers the push lane without bypassing permissions'}
 if forbidden and a.write_fallback_trigger:
  result['nonce_trigger']=write_nonce()
 print(json.dumps(result,sort_keys=True));return 1 if not forbidden else 0
if __name__=='__main__':sys.exit(main())
