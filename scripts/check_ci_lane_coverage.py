#!/usr/bin/env python3
"""Check that every pytest file and validator script is covered by CI."""
import argparse,json,re,sys
from pathlib import Path

def coverage(root=Path('.')):
    tests=sorted(p.name for p in (root/'tests').glob('test_*.py'))
    workflows={p.name:p.read_text() for p in (root/'.github/workflows').glob('*.yml')}
    full_suite=any(re.search(r'python3?\s+-m\s+pytest\s+tests(?:\s|$)',text) for text in workflows.values())
    covered={t:full_suite or any(t in text for text in workflows.values()) for t in tests}
    missing_tests=[t for t,ok in covered.items() if not ok]
    validators=sorted(p.name for p in (root/'scripts').glob('validate_*.py'))
    missing_validators=[]
    validator_coverage={}
    for v in validators:
        stem=v[len('validate_'):-3]
        matches=[t for t in tests if stem in t and covered.get(t)]
        validator_coverage[v]=matches
        if not matches: missing_validators.append(v)
    problems=[]
    if missing_tests: problems.append('tests missing from CI lanes: '+','.join(missing_tests))
    if missing_validators: problems.append('validators missing covering CI tests: '+','.join(missing_validators))
    return {'schema':'mumei-audit-consumer-pilot.ci-lane-coverage/v0','outcome':'verified' if not problems else 'not_established','problems':problems,'full_suite_lane_present':full_suite,'test_count':len(tests),'validator_count':len(validators),'validator_coverage':validator_coverage,'boundary':'CI lane coverage only; never test correctness or evidence correctness'}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--root',type=Path,default=Path('.')); a=ap.parse_args()
    r=coverage(a.root); print(json.dumps(r,sort_keys=True))
    return 1 if r['problems'] else 0
if __name__=='__main__': sys.exit(main())
