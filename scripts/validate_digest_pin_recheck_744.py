#!/usr/bin/env python3
import hashlib,json,re,sys
from pathlib import Path
R=Path('evidence/digest-pin-recheck-744');O=Path('evidence/benchmark-remeasurement/2026-12-06-llm-contract/producer-results')
MAP={'proofs/results/llm-contract-openai__gpt-6-luna.json':O/'llm-contract-openai__gpt-6-luna.json','proofs/results/mumei.json':O/'mumei.json','proofs/results/mumei-llm-openai__gpt-6-luna.json':O/'mumei-llm-openai__gpt-6-luna.json','proofs/mutation-survival/defect-directed-sensitivity.json':R/'defect-directed-sensitivity.json','proofs/mutation-survival/llm-contract-survival.json':R/'llm-contract-survival.json'}
def compute():
 doc=(R/'2026-12-06-llm-contract-arm-remeasurement.md').read_text();sec=doc.split('## Raw artifact digest pins')[1];pairs=re.findall(r'- `([^`]+)`(?: \([^\n]+\))?:\n  `([0-9a-f]{64})`',sec);rows=[];problems=[]
 for p,h in pairs:
  f=MAP.get(p);ok=f and f.is_file() and hashlib.sha256(f.read_bytes()).hexdigest()==h
  rows.append({'source_path':p,'pinned_sha256':h,'consumer_path':str(f),'match':bool(ok)})
  if not ok:problems.append('digest mismatch '+p)
 return rows,problems
def validate():
 rows,problems=compute();return {'schema':'mumei-audit-consumer-pilot.digest-pin-recheck-744-validation/v0','outcome':'verified' if len(rows)==5 and not problems else 'not_established','problems':problems,'inventory':{'digest_pins':len(rows),'matches':sum(x['match'] for x in rows)},'rows':rows,'boundary':'byte digest consistency only; never correctness, measurement truth, approval, or outcome-quality evidence'}
if __name__=='__main__':print(json.dumps(validate(),sort_keys=True))
