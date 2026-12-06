#!/usr/bin/env python3
import argparse,json
from pathlib import Path
S='mumei-audit-consumer-pilot.migration-readiness-evolution-profile/v0';ROOT={'schema','profile_id','producer_schema','evolution_kind','prior_form_regression','added_top_level_keys','added_traceability_row_keys','unlink_classification_by_status','unknown_unlink_classification','unlink_classification_note','decision_classification_note','slice_evidence_notes','boundary'};NOTES={'proof_certificate_present','proof_certificate_absent','vacuity_witnesses_present','vacuity_witnesses_absent'};STATUSES={'rejected','assumed','needs_review','unformalized','formalized'}
def strict(p):
 def h(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=h)
def validate(repo,p):
 pr=[]
 try:d=strict(p)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 if set(d)!=ROOT:pr.append('exact root keys violation')
 if d.get('schema')!=S:pr.append('schema mismatch')
 if d.get('profile_id')!='migration-readiness-additive-slice-evidence/v0':pr.append('profile id mismatch')
 if d.get('producer_schema')!='mumei-demo.migration-readiness/v0':pr.append('producer schema mismatch')
 if d.get('evolution_kind')!='additive_exact_rederivation':pr.append('evolution kind mismatch')
 if d.get('added_top_level_keys')!=['decision_classification_coverage','slice_evidence']:pr.append('added top-level keys mismatch')
 if d.get('added_traceability_row_keys')!=['unlink_classification']:pr.append('added traceability row keys mismatch')
 m=d.get('unlink_classification_by_status')
 if not isinstance(m,dict) or set(m)!=STATUSES:pr.append('unlink status map exact keys violation')
 elif len(set(m.values()))!=4 or 'unclassified_unlink_state' in m.values():pr.append('unlink classification vocabulary invalid')
 if d.get('unknown_unlink_classification')!='unclassified_unlink_state':pr.append('unknown unlink classification mismatch')
 n=d.get('slice_evidence_notes')
 if not isinstance(n,dict) or set(n)!=NOTES:pr.append('slice evidence notes exact keys violation')
 elif not all('never' in v for v in n.values()):pr.append('slice evidence notes must carry negative boundary')
 for key in ['unlink_classification_note','decision_classification_note','prior_form_regression','boundary']:
  if not isinstance(d.get(key),str) or not d[key]:pr.append(f'{key} missing')
 if 'never producer correctness' not in str(d.get('boundary')):pr.append('boundary insufficient')
 return {'schema':'mumei-audit-consumer-pilot.migration-readiness-evolution-profile-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'profile_id':d.get('profile_id'),'unlink_class_count':len(set((m or {}).values())) if isinstance(m,dict) else 0},'boundary':'compatibility profile structural validation only; never correctness or outcome-quality evidence'}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
