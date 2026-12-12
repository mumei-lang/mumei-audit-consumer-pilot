#!/usr/bin/env python3
"""Fail-closed validation for fresh-adopter golden-path migration artifacts."""
import argparse,json
from pathlib import Path
try:
 import evidence_containment as ec
except ImportError:
 import sys as _sysc
 _sysc.path.insert(0,str(Path(__file__).resolve().parent))
 import evidence_containment as ec
SCHEMA='mumei-audit-consumer-pilot.fresh-adopter-path/v0'
TOP={'schema','path_id','golden_path','clean_fixture','path_mode','required_step_order','prohibited_deviations','clean_requirements','source_compatibility_expectation','boundary'}
ORDER=['pre_register','capture_start','read_noise_gate_inputs','execute_noise_gate','capture_periodic_lane','capture_suppression_governance','record_friction','record_reviewer_time','validate_closeout']
DEVS={'preexisting_adoption_state','workflow_dispatch_permission_failure','historical_suppression_rationale_unavailable','reviewer_time_logging_backfilled','periodic_trigger_ordering_deviation','preregistration_prose_timestamp_imprecise'}
REQ={'pre_registration_before_start','freshness_before_scoring','trigger_fallback_absent','reviewer_time_occurrence_ordered','friction_log_empty','supersession_records_absent'}
def load(p,pr):
 try:return json.loads(p.read_text())
 except Exception:pr.append(f'{p}: unreadable json');return None
def validate(repo,path):
 pr=[];d=load(path,pr)
 if d is None:return out(pr)
 if set(d)!=TOP:pr.append('exact keys violation')
 if d.get('schema')!=SCHEMA:pr.append('schema mismatch')
 if d.get('path_mode')!='fresh_adopter_validation_only':pr.append('path_mode mismatch')
 if d.get('required_step_order')!=ORDER:pr.append('required_step_order mismatch')
 if set(d.get('prohibited_deviations',[]))!=DEVS:pr.append('prohibited deviation closed set mismatch')
 if set(d.get('clean_requirements',{}))!=REQ or not all(d.get('clean_requirements',{}).values()):pr.append('clean requirements must be exact true set')
 # pre-read closure on both repo-relative document references: symlinked or
 # non-regular carriers are never opened
 def load_closed(key):
  rel=d.get(key,'')
  rp=ec.pin_read_problems(repo,rel) if isinstance(rel,str) else [f'{key} path is not a string']
  if rp:pr.extend(rp);return None
  return load(repo/rel,pr)
 gp=load_closed('golden_path');cf=load_closed('clean_fixture')
 if isinstance(gp,dict):
  if gp.get('step_order')!=d.get('required_step_order'):pr.append('golden path step order integration mismatch')
  records={r for s in gp.get('steps',[]) for r in s.get('expected_records',[]) if r.startswith('raw/')}
 else:records=set()
 if isinstance(cf,dict):
  exp=d.get('source_compatibility_expectation',{})
  if cf.get('fixture_family')!=exp.get('fixture_family') or cf.get('cleanliness')!=exp.get('cleanliness'):pr.append('source fixture compatibility mismatch')
  if len(cf.get('declared_deviations',[]))<exp.get('minimum_declared_deviation_count',1):pr.append('source fixture deviation expectation mismatch')
  missing=set(cf.get('required_records',[]))-records
  if missing:pr.append('golden path does not cover fixture records: '+','.join(sorted(missing)))
  if not set(cf.get('declared_deviations',[])).issubset(set(d.get('prohibited_deviations',[]))):pr.append('source contains unknown deviation')
 if 'never correctness' not in d.get('boundary','') or 'not clean' not in d.get('boundary',''):pr.append('boundary insufficient')
 return out(pr)
def out(pr):return {'schema':'mumei-audit-consumer-pilot.fresh-adopter-path-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'boundary':'fresh-adopter structure only; never correctness, adequacy, approval, adoption success, productivity, semantic equivalence, lane reliability, operational success, or outcome-quality evidence'}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('path',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.path),sort_keys=True))
if __name__=='__main__':main()
