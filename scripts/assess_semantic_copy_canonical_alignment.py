#!/usr/bin/env python3
"""Assess the consumer canonical compatibility profile against the round-6 canonical spec.

This is a consumer-owned specification-fixture assessment. It does not import or
execute producer machinery and never inspects round-6 outcomes.
"""
import argparse,json,sys
from pathlib import Path
import semantic_copy_tier as consumer

SCHEMA='mumei-audit-consumer-pilot.semantic-copy-canonical-alignment/v0'
BOUNDARY='specification compatibility assessment only — never copy intent, correctness, adequacy, approval, detection, resolution, separation, measurement outcome, or semantic-equivalence evidence'
CANONICAL_SPEC_REFERENCE={'repository':'mumei-lang/mumei-demo','revision':'42a9a74cd9c41bd5d4ec69953c6a1b656a5ac5bb','file':'docs/iteration2/semantic_copy_canonical_spec.md','file_sha256':'41b46ba2d7067d49f21aea3890844f545e8502948e4542e9a121be430caa5c17'}
EXPECTED_KEYWORDS={'and','or','not','implies','true','false','forall','exists','if','then','else','let','in'}
CASES=[
 {'name':'byte identical','candidate':'x >= 0','baseline':'x >= 0','expected':'byte-identical'},
 {'name':'whitespace around operator','candidate':'x  >=  0','baseline':'x>=0','expected':'whitespace-normalized'},
 {'name':'whitespace removal merges adjacent identifiers','candidate':'a b','baseline':'ab','expected':'whitespace-normalized'},
 {'name':'alpha renamed baseline copy','candidate':'x <= y and x >= 0','baseline':'a <= b and a >= 0','expected':'alpha-renamed-semantic-copy'},
 {'name':'numeric literal difference','candidate':'x >= 1','baseline':'x >= 0','expected':'other'},
 {'name':'keyword difference','candidate':'x >= 0 or x <= y','baseline':'x >= 0 and x <= y','expected':'other'},
 {'name':'inconsistent renaming','candidate':'x <= x','baseline':'a <= b','expected':'other'},
 {'name':'member access independent identifiers','candidate':'result.total >= total','baseline':'value.count >= count','expected':'alpha-renamed-semantic-copy'},
]

def assess():
 rows=[]; problems=[]
 for case in CASES:
  got=consumer.canonical_tier(case['candidate'].encode(),case['baseline'].encode())
  ok=got==case['expected']
  if not ok: problems.append(case['name']+': expected '+case['expected']+' computed '+got)
  rows.append({**case,'consumer_actual':got,'matches_canonical_spec':ok})
 checks={
  'tier_vocabulary_exact_closed_set':consumer.CANONICAL_TIERS==['byte-identical','whitespace-normalized','alpha-renamed-semantic-copy','other'],
  'whitespace_removal_not_folding':consumer.collapse_whitespace('a b')=='ab',
  'keyword_closed_set_exact':set(consumer.KEYWORDS)==EXPECTED_KEYWORDS,
  'alpha_candidate_baseline_not_exemplar':consumer.canonical_tier(b'x==y',b'a==b')=='alpha-renamed-semantic-copy',
  'candidate_exemplar_m5_separate':'exemplar' not in consumer.CANONICAL_ROW_KEYS,
  'input_closure_candidate_baseline_only':{'candidate','baseline'}.issubset(consumer.CANONICAL_ROW_KEYS) and 'exemplar' not in consumer.CANONICAL_ROW_KEYS,
  'coverage_state_total_with_prohibition_exclusion':{'direct_copy_prohibited','measured'}.issubset(consumer.CANONICAL_ROW_KEYS),
 }
 for k,v in checks.items():
  if not v: problems.append(k+': check failed')
 return {'schema':SCHEMA,'canonical_spec_reference':CANONICAL_SPEC_REFERENCE,'profile':consumer.CANONICAL_PROFILE,'outcome':'aligned' if not problems else 'diverged','checks':checks,'case_rows':rows,'problems':problems,'historical_divergence_resolution':'supersedes the pre-resolution diagnostic without rewriting it; candidate-baseline 3-tier measurement is canonical, and candidate-exemplar M5 remains a separate measurement','boundary':BOUNDARY}

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path);a=ap.parse_args();r=assess();text=json.dumps(r,indent=2,sort_keys=True)+'\n'
 if a.output:a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(text)
 else:print(text,end='')
 return 0 if r['outcome']=='aligned' else 1
if __name__=='__main__':sys.exit(main())
