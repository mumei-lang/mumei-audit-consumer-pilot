#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.validate_schema_registry_crosscheck import validate as validate_crosscheck

S='mumei-audit-consumer-pilot.schema-registry-crosscheck-tracking/v0';OUT='mumei-audit-consumer-pilot.schema-registry-crosscheck-tracking-validation/v0'
KEYS={'schema','tracking_id','crosscheck_profile','baseline','transition_vocabulary','boundary'};BASE={'producer_commit','integration_state','gap_literals'}
BASE_GAPS=['mumei-demo.easter3-evidence-pack/v0','mumei-demo.iteration2-replay-sidecar/v0','mumei-demo.payment-ledger-evidence-pack/v0'];VOCAB=['unchanged_not_established','partial_resolution','resolved','regression_or_new_gap']
def load(p):
 try:return json.loads(p.read_text())
 except Exception:return None
try:
    from scripts.evidence_containment import pin_read_problems as _pin_read_problems
    from scripts.evidence_containment import strict_relpath as _strict_relpath
except ModuleNotFoundError:  # direct script execution
    from evidence_containment import pin_read_problems as _pin_read_problems
    from evidence_containment import strict_relpath as _strict_relpath
def safe(x):
    """Canonical containment validation lives in evidence_containment."""
    return _strict_relpath(x) is not None
def validate(repo,p):
 pr=[];d=load(p)
 if not isinstance(d,dict):return out(pr+['tracking artifact unreadable'])
 if set(d)!=KEYS:pr.append('exact root keys violation')
 if d.get('schema')!=S:pr.append('schema mismatch')
 if d.get('tracking_id')!='schema-registry-batch-d-reverification/v0':pr.append('tracking_id mismatch')
 if not safe(d.get('crosscheck_profile')):pr.append('unsafe crosscheck profile path');return out(pr)
 b=d.get('baseline')
 if not isinstance(b,dict) or set(b)!=BASE:pr.append('baseline exact keys violation');b={}
 if b.get('producer_commit')!='77b7e9b05223d72b31e1adeeb253be4c3567ab7c':pr.append('baseline producer commit mismatch')
 if b.get('integration_state')!='not_established':pr.append('baseline integration state mismatch')
 if b.get('gap_literals')!=BASE_GAPS:pr.append('baseline gap literal set/order mismatch')
 if d.get('transition_vocabulary')!=VOCAB:pr.append('transition vocabulary mismatch')
 # pre-read closure on the crosscheck profile reference itself: a symlinked
 # or non-regular carrier is never opened by the nested crosscheck read
 rp=_pin_read_problems(repo,d['crosscheck_profile'])
 if rp:pr.extend(rp);return out(pr)
 cv=validate_crosscheck(repo,repo/d['crosscheck_profile'])
 if cv.get('outcome')!='verified':pr.append('current crosscheck validation not verified');current=[]
 else:current=sorted(x['schema_literal'] for x in cv.get('entries',[]) if x.get('classification')=='integration_gap')
 base=sorted(BASE_GAPS);resolved=sorted(set(base)-set(current));persisting=sorted(set(base)&set(current));new=sorted(set(current)-set(base))
 if new:transition='regression_or_new_gap'
 elif not current:transition='resolved'
 elif len(current)<len(base):transition='partial_resolution'
 else:transition='unchanged_not_established'
 inv={'baseline_gaps':len(base),'current_gaps':len(current),'resolved':resolved,'persisting':persisting,'new':new,'transition_state':transition,'current_integration_state':cv.get('integration_state')}
 if 'transition tracking' not in d.get('boundary','') or 'never schema correctness' not in d.get('boundary',''):pr.append('boundary insufficient')
 return out(pr,inv)
def out(pr,inv=None):
 r={'schema':OUT,'outcome':'verified' if not pr else 'not_established','problems':pr,'boundary':'schema-registry integration-state transition tracking only; never schema correctness, registry completeness, consumer correctness, approval, semantic equivalence, measurement truth, or outcome-quality evidence'}
 if inv:r['inventory']=inv
 return r
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
