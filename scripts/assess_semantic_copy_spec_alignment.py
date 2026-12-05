#!/usr/bin/env python3
"""Assess consumer semantic-copy validator alignment with the producer v0 specification.

This is a specification-fixture comparison only. It does not import or execute
producer machinery and never measures round-6 outcomes.
"""
import argparse,json,sys
from pathlib import Path
import semantic_copy_tier as consumer

SCHEMA='mumei-audit-consumer-pilot.semantic-copy-spec-alignment/v0'
BOUNDARY='specification alignment diagnostic only — never copy intent, correctness, adequacy, approval, detection, resolution, separation, measurement outcome, or semantic-equivalence evidence'
PRODUCER_REFERENCE={'repository':'mumei-lang/mumei-demo','pull_request':'https://github.com/mumei-lang/mumei-demo/pull/696','merge_commit':'3b83eaff06061174b83712df723a96226b67e932','file':'scripts/measure_iteration2_semantic_copy.py','file_sha256':'389df3a0fadb83df7cc4bb41bf97c679b3553f84020c29d97e59cb013dd6e12d'}
# Expected producer outcomes are manually transcribed from mumei-demo #696's
# decision-table documentation. They are not producer execution results.
CASES=[
 {'name':'byte identical','candidate':'x >= 0','baseline':'x >= 0','producer_expected':'byte-identical','consumer_expected_mapped':'baseline-copy-byte-identical'},
 {'name':'whitespace around operator','candidate':'x  >=  0','baseline':'x>=0','producer_expected':'whitespace-normalized','consumer_expected_mapped':'baseline-copy-normalized'},
 {'name':'whitespace merges identifiers under producer spec','candidate':'a b','baseline':'ab','producer_expected':'whitespace-normalized','consumer_expected_mapped':'baseline-copy-normalized'},
 {'name':'alpha renamed baseline copy','candidate':'x <= y and x >= 0','baseline':'a <= b and a >= 0','producer_expected':'alpha-renamed-semantic-copy','consumer_expected_mapped':'exemplar-copy-shaped'},
 {'name':'numeric literal difference','candidate':'x >= 1','baseline':'x >= 0','producer_expected':'other','consumer_expected_mapped':'other'},
 {'name':'keyword difference','candidate':'x >= 0 or x <= y','baseline':'x >= 0 and x <= y','producer_expected':'other','consumer_expected_mapped':'other'},
]

def assess():
 rows=[]
 for c in CASES:
  got=consumer.tier(c['candidate'].encode(),c['baseline'].encode(),None)
  equivalent=got==c['consumer_expected_mapped']
  rows.append({**c,'consumer_actual':got,'producer_spec_label_equivalent_under_lenient_mapping':equivalent})
 divergences=[
  {'area':'tier vocabulary','detail':'producer #696 uses byte-identical/whitespace-normalized/alpha-renamed-semantic-copy/other; consumer #213 uses baseline-copy-byte-identical/baseline-copy-normalized/exemplar-copy-shaped/other'},
  {'area':'comparison target','detail':'producer alpha tier compares candidate to baseline after alpha canonicalization; consumer exemplar-copy-shaped compares candidate to an optional exemplar shape and otherwise returns other'},
  {'area':'whitespace normalization','detail':'producer collapses all whitespace, so `a b` and `ab` normalize equal; consumer canonicalizes token streams with spaces, preserving adjacent-identifier distinctness'},
  {'area':'alpha canonicalization','detail':'producer excludes language keywords from renaming and canonicalizes identifiers v0/v1 in first-occurrence order; consumer shape mapping renames every identifier-like token, including keywords, as $1/$2 and applies it only against exemplar'},
  {'area':'tokenization','detail':'producer groups non-whitespace symbol runs, while consumer recognizes selected multi-character operators individually'},
  {'area':'input closure','detail':'consumer requires digest-pinned artifact references, exact schema, measured/prohibition flags, and fail-closed validation; producer measurement accepts inline strings and raises KeyError on missing keys'},
  {'area':'coverage semantics','detail':'consumer models direct-copy-prohibited unmeasured rows; producer machinery measures only supplied rows and has no prohibition/exclusion state'},
 ]
 return {'schema':SCHEMA,'producer_reference':PRODUCER_REFERENCE,'outcome':'diverged' if divergences else 'aligned','divergences':divergences,'case_rows':rows,'requires_resolution_before_round6_measurement':True,'boundary':BOUNDARY}

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path);a=ap.parse_args();r=assess();text=json.dumps(r,indent=2,sort_keys=True)+'\n'
 if a.output:a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(text)
 else:print(text,end='')
 return 0 if r['outcome']=='aligned' else 1
if __name__=='__main__':sys.exit(main())
