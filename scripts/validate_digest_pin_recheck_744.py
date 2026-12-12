#!/usr/bin/env python3
import hashlib
import json
import re
import sys
from pathlib import Path

try:
    from scripts.evidence_containment import evidence_components, pin_read_problems
except ModuleNotFoundError:
    from evidence_containment import evidence_components, pin_read_problems
R=Path('evidence/digest-pin-recheck-744');O=Path('evidence/benchmark-remeasurement/2026-12-06-llm-contract/producer-results')
MAP={'proofs/results/llm-contract-openai__gpt-6-luna.json':O/'llm-contract-openai__gpt-6-luna.json','proofs/results/mumei.json':O/'mumei.json','proofs/results/mumei-llm-openai__gpt-6-luna.json':O/'mumei-llm-openai__gpt-6-luna.json','proofs/mutation-survival/defect-directed-sensitivity.json':R/'defect-directed-sensitivity.json','proofs/mutation-survival/llm-contract-survival.json':R/'llm-contract-survival.json'}
FIXED_READS=[(R,'2026-12-06-llm-contract-arm-remeasurement.md'),(O,'llm-contract-openai__gpt-6-luna.json'),(O,'mumei.json'),(O,'mumei-llm-openai__gpt-6-luna.json'),(R,'defect-directed-sensitivity.json'),(R,'llm-contract-survival.json')]
def read_closure():
    # Canonical pre-read closure for the fixed digest report/producer artifact
    # reads: symlinked root/ancestor components and symlinked/non-regular
    # carriers are fail-closed problems before any evidence byte is read.
    # Absence yields no closure problem — it stays ordinary evidence semantics.
    problems=[]
    for root,rel in FIXED_READS:
        for path,display in evidence_components(root):
            if path.is_symlink():
                problems.append(f'evidence path component is a symlink ({display})')
        problems+=pin_read_problems(root,rel)
    return problems
def compute():
 closure=read_closure()
 if closure:
  raise ValueError('fixed evidence read closure — zero bytes read: '+'; '.join(closure[:3]))
 doc=(R/'2026-12-06-llm-contract-arm-remeasurement.md').read_text();sec=doc.split('## Raw artifact digest pins')[1];pairs=re.findall(r'- `([^`]+)`(?: \([^\n]+\))?:\n  `([0-9a-f]{64})`',sec);rows=[];problems=[]
 for p,h in pairs:
  f=MAP.get(p);ok=f and f.is_file() and hashlib.sha256(f.read_bytes()).hexdigest()==h
  rows.append({'source_path':p,'pinned_sha256':h,'consumer_path':str(f),'match':bool(ok)})
  if not ok:problems.append('digest mismatch '+p)
 return rows,problems
def validate():
 try:rows,problems=compute()
 except Exception:  # noqa: BLE001 — malformed vendored evidence is fail-closed, never fatal
  return {'schema':'mumei-audit-consumer-pilot.digest-pin-recheck-744-validation/v0','outcome':'not_established','problems':['vendored evidence unreadable: ValueError'],'inventory':{'digest_pins':0,'matches':0},'rows':[],'boundary':'byte digest consistency only; never correctness, measurement truth, approval, or outcome-quality evidence'}
 return {'schema':'mumei-audit-consumer-pilot.digest-pin-recheck-744-validation/v0','outcome':'verified' if len(rows)==5 and not problems else 'not_established','problems':problems,'inventory':{'digest_pins':len(rows),'matches':sum(x['match'] for x in rows)},'rows':rows,'boundary':'byte digest consistency only; never correctness, measurement truth, approval, or outcome-quality evidence'}
if __name__=='__main__':print(json.dumps(validate(),sort_keys=True))
