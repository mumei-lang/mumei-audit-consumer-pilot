#!/usr/bin/env python3
import argparse,json
from pathlib import Path
S='mumei-audit-consumer-pilot.v074-release-readiness-inventory/v0';T={'schema','entries','boundary'};E={'element','state','reason','evidence_references'};STATES={'established','partial','gap','not_established','out_of_scope'}
EXPECTED={'schema_registry_completeness':'established','acceptance_vocabulary':'established','evidence_join_bridge':'partial','weekly_lane_evidence_accumulation':'gap','measurement_series_exit_criteria':'partial','adoption_noise_model':'partial','digest_reporting_discipline':'established','ci_lane_coverage':'established','t7_consumer_journey_evidence':'partial','semantic_copy_consumer_validation':'established','suppression_provenance':'partial','b5_instrumentation':'partial','clean_journey_fixtures':'partial'}
def validate(repo,p):
 pr=[]
 try:d=json.loads(p.read_text())
 except Exception:return out(['strict json unreadable'])
 if set(d)!=T or d.get('schema')!=S:pr.append('root exact keys/schema violation')
 xs=d.get('entries',[])
 if len(xs)!=13:pr.append('exactly 13 contract entries required')
 seen=set()
 for i,x in enumerate(xs if isinstance(xs,list) else []):
  if not isinstance(x,dict) or set(x)!=E:pr.append(f'entries[{i}] exact keys violation');continue
  if x['element'] in seen:pr.append(f'{x["element"]}: duplicate')
  seen.add(x['element'])
  if x['state'] not in STATES:pr.append(f'{x["element"]}: invalid state')
  elif EXPECTED.get(x['element'])!=x['state']:pr.append(f'{x["element"]}: state does not match pinned honest inventory')
  if not x['reason'] or not isinstance(x['evidence_references'],list) or not x['evidence_references']:pr.append(f'{x["element"]}: reason/evidence required')
  else:
   for r in x['evidence_references']:
    if not (repo/r).exists():pr.append(f'{x["element"]}: missing evidence reference {r}')
 if 'never' not in d.get('boundary','') and 'no scalar score' not in d.get('boundary',''):pr.append('boundary insufficient')
 return out(pr)
def out(pr):return {'schema':'mumei-audit-consumer-pilot.v074-release-readiness-inventory-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'boundary':'readiness inventory structure only; no release decision or outcome quality'}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('metrics',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.metrics),sort_keys=True))
if __name__=='__main__':main()
