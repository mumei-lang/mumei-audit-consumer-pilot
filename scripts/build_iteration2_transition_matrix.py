#!/usr/bin/env python3
"""Build a digest-bound iteration-2 round transition matrix.

Consumer-side analysis tooling. It normalizes producer-recorded report rows,
refusal rows, cohort membership, and observable candidate/baseline ensures
copy-shape facts. It never treats producer classifications as correctness,
resolution truth, semantic equivalence, or copy intent proof.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import re
import sys
from collections import Counter
from pathlib import Path

SCHEMA='mumei-audit-consumer-pilot.iteration2-transition-matrix/v0'
COPY_SCHEMA='mumei-audit-consumer-pilot.observable-copy-shape/v0'
BOUNDARY='cross-round producer-record comparison only — never correctness, adequacy, approval, live defect detection, resolution truth, separation, semantic equivalence, copy intent, or outcome-quality evidence'
TIER_ORDER=['baseline-copy-byte-identical','baseline-copy-normalized','exemplar-copy-shaped','other','other-or-exemplar-unresolved','not_measured']
EXEMPLAR_IDENTIFIERS=('nwritten','srclen','bufsize')
EXEMPLAR_ARITHMETIC_SHAPE=re.compile(r'srclen\s*<=\s*bufsize\s*(implies|==>).{0,80}==\s*srclen',re.DOTALL)

def sha(b):return hashlib.sha256(b).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def norm(s):return re.sub(r'\s+','',s)

def no_duplicates(pairs):
 out={}
 for k,v in pairs:
  if k in out:raise ValueError('duplicate JSON key: '+str(k))
  out[k]=v
 return out

def load(path):
 try:return json.loads(path.read_bytes().decode('utf-8'),object_pairs_hook=no_duplicates)
 except (OSError,UnicodeDecodeError,json.JSONDecodeError,ValueError) as e:raise ValueError(str(path)+': '+str(e)) from None

def key_id(x):return x['id']+'/run'+str(x['run'])
def cohort_key(x):
 if not isinstance(x,dict) or not isinstance(x.get('id'),str) or not isinstance(x.get('run'),int):raise TypeError('malformed cohort key')
 return key_id(x)

def artifact(root,ref):
 if not isinstance(ref,str) or not ref.startswith('artifact://') or '..' in ref:raise ValueError('bad artifact reference '+str(ref))
 p=root/ref[len('artifact://'):]
 if not p.is_file():raise ValueError('missing artifact '+str(ref))
 return p

def copy_shape(candidate_ensures,baseline_ensures,reference_ensures):
 if candidate_ensures==baseline_ensures:return 'baseline-copy-byte-identical'
 if norm(candidate_ensures)==norm(baseline_ensures):return 'baseline-copy-normalized'
 if reference_ensures is None:return 'other-or-exemplar-unresolved'
 for ident in EXEMPLAR_IDENTIFIERS:
  if re.search(r'\b'+ident+r'\b',candidate_ensures) and not re.search(r'\b'+ident+r'\b',reference_ensures):return 'exemplar-copy-shaped'
 if EXEMPLAR_ARITHMETIC_SHAPE.search(candidate_ensures) and not EXEMPLAR_ARITHMETIC_SHAPE.search(reference_ensures):return 'exemplar-copy-shaped'
 return 'other'

def plan_keys(plan):
 out={}
 for cname,c in sorted((plan.get('cohorts') or {}).items()):
  if not isinstance(c,dict):raise TypeError('malformed cohort '+cname)
  for x in c.get('keys') or []:
   k=cohort_key(x)
   if k in out:raise ValueError('duplicate planned row '+k)
   out[k]=cname
 return out

def read_round(root,label):
 if not root.is_dir():raise ValueError('round root missing: '+str(root))
 plan=load(root/'plan.json')
 planned=plan_keys(plan)
 bench=load(root/'inputs/benchmark.json')
 cases={}
 for c in bench.get('cases') or []:
  if not isinstance(c,dict) or 'id' not in c or 'run' not in c:raise ValueError(label+' malformed benchmark case')
  k=key_id(c)
  if k in cases:raise ValueError(label+' duplicate benchmark case '+k)
  cases[k]=c
 refusals={}
 rp=root/'candidates/refusals.json'
 if rp.is_file():
  rd=load(rp)
  for e in rd.get('entries') or []:refusals[cohort_key(e.get('cohort_key') or e)]=e
 reports=[];measured={}
 for rp in sorted(root.glob('report.*.json')):
  data=rp.read_bytes();doc=json.loads(data.decode('utf-8'),object_pairs_hook=no_duplicates)
  reports.append({'file':rp.name,'sha256':sha(data),'byte_count':len(data),'rows':len(doc.get('rows') or [])})
  for row in doc.get('rows') or []:
   k=cohort_key(row.get('cohort_key'))
   if k in measured:raise ValueError(label+' duplicate measured row '+k)
   measured[k]=(row,doc.get('cohort'))
 states={}
 for k in sorted(set(planned)|set(measured)|set(refusals)):
  if k in measured:
   row,cohort=measured[k]
   candref=(row.get('candidate_artifact') or {}).get('reference')
   if candref is None:raise ValueError(label+' '+k+' missing candidate artifact reference')
   cp=artifact(root,candref);cb=cp.read_bytes()
   if sha(cb)!=(row.get('candidate_artifact') or {}).get('sha256'):raise ValueError(label+' '+k+' candidate digest mismatch')
   cand=json.loads(cb.decode('utf-8'),object_pairs_hook=no_duplicates)
   bc=cases.get(k)
   if bc is None:raise ValueError(label+' '+k+' missing benchmark case')
   if not isinstance(cand.get('ensures'),str) or not isinstance(bc.get('ensures'),str):raise ValueError(label+' '+k+' ensures unavailable')
   reference_ensures=cand.get('reference_ensures') if isinstance(cand.get('reference_ensures'),str) else None
   shape=copy_shape(cand['ensures'],bc['ensures'],reference_ensures)
   states[k]={'state':'measured','classification':row.get('classification'),'cohort':cohort,'copy_shape':shape,'candidate_sha256':sha(cb),'post_buggy_outcome':row.get('post_replacement_buggy_outcome'),'post_fixed_outcome':row.get('post_replacement_fixed_outcome'),'copy_shape_schema':COPY_SCHEMA,'exemplar_reference_input':'absent' if reference_ensures is None else 'candidate_supplied'}
  elif k in refusals:states[k]={'state':'generation_refused','classification':None,'cohort':planned.get(k),'copy_shape':'not_measured'}
  elif k in planned:states[k]={'state':'planned_not_measured_pre_refusal' if not refusals else 'planned_not_measured_unexplained','classification':None,'cohort':planned.get(k),'copy_shape':'not_measured'}
 return {'label':label,'root':str(root),'planned':planned,'refusals':refusals,'measured':measured,'states':states,'reports':reports,'refusal_schema':'present' if rp.is_file() else 'absent'}

def build(rounds):
 allkeys=sorted(set().union(*(set(r['planned'])|set(r['measured'])|set(r['refusals']) for r in rounds)))
 lineage=[]
 for k in allkeys:
  cid,runpart=k.split('/run');entry={'id':cid,'run':int(runpart),'rounds':{}}
  for r in rounds:
   st=r['states'].get(k)
   if st is None:st={'state':'absent_from_plan','classification':None,'cohort':None,'copy_shape':'not_measured'}
   entry['rounds'][r['label']]=st
  lineage.append(entry)
 transitions=[]
 for a,b in itertools.pairwise(rounds):
  counts=Counter()
  for e in lineage:
   sa=e['rounds'][a['label']];sb=e['rounds'][b['label']]
   def state(x):
    if x['state']!='measured':return x['state']
    return 'measured:'+str(x['classification'])
   counts[state(sa)+' -> '+state(sb)]+=1
  transitions.append({'from_round':a['label'],'to_round':b['label'],'transitions':[{'transition':k,'rows':v} for k,v in sorted(counts.items())]})
 defects=[]
 for cid in sorted({e['id'] for e in lineage}):
  rows=[e for e in lineage if e['id']==cid]
  for r in rounds:
   cls=Counter();shape=Counter();stc=Counter()
   for e in rows:
    x=e['rounds'][r['label']];stc[x['state']]+=1;shape[x.get('copy_shape') or 'not_measured']+=1
    if x['state']=='measured':cls[str(x['classification'])]+=1
   defects.append({'defect_id':cid,'round':r['label'],'row_count':len(rows),'state_counts':dict(sorted(stc.items())),'classification_counts':dict(sorted(cls.items())),'copy_shape_counts':dict(sorted(shape.items()))})
 round_summary=[]
 for r in rounds:
  cc=Counter();sc=Counter();sh=Counter()
  for st in r['states'].values():
   sc[st['state']]+=1;sh[st.get('copy_shape') or 'not_measured']+=1
   if st['state']=='measured':cc[str(st['classification'])]+=1
  round_summary.append({'round':r['label'],'state_counts':dict(sorted(sc.items())),'classification_counts':dict(sorted(cc.items())),'copy_shape_counts':dict(sorted(sh.items())),'reports':r['reports'],'refusal_schema':r['refusal_schema']})
 return {'schema':SCHEMA,'boundary':BOUNDARY,'copy_shape_semantics':{'schema':COPY_SCHEMA,'decision_order':TIER_ORDER,'exemplar_limitation':'rounds 1-4 do not carry a first-class digest-pinned reference_ensures artifact; rows that are neither baseline-copy tier are therefore other-or-exemplar-unresolved unless candidate_supplied reference text exists'},'rounds':round_summary,'row_lineage':lineage,'transitions':transitions,'defect_round_matrix':defects}

def render(doc):
 lines=['# Iteration-2 round transition matrix','','Boundary: '+doc['boundary'],'','## Round summary','','| round | measured | generation_refused | other states | classifications | copy shapes |','|---|---:|---:|---|---|---|']
 for r in doc['rounds']:
  sc=r['state_counts'];other=', '.join(f'{k}:{v}' for k,v in sc.items() if k not in {'measured','generation_refused'}) or 'none'
  cls=', '.join(f'{k}:{v}' for k,v in r['classification_counts'].items()) or 'none'
  sh=', '.join(f'{k}:{v}' for k,v in r['copy_shape_counts'].items() if v) or 'none'
  lines.append(f"| {r['round']} | {sc.get('measured',0)} | {sc.get('generation_refused',0)} | {other} | {cls} | {sh} |")
 lines+=['','## Adjacent-round row-state transitions','']
 for t in doc['transitions']:
  lines.append('### '+t['from_round']+' → '+t['to_round']);lines.append('');lines.append('| transition | rows |');lines.append('|---|---:|')
  for x in t['transitions']:lines.append('| '+x['transition']+' | '+str(x['rows'])+' |')
  lines.append('')
 lines+=['## Defect × round matrix','','| defect | round | states | classifications | copy shapes |','|---|---|---|---|---|']
 for d in doc['defect_round_matrix']:
  fmt=lambda x:', '.join(f'{k}:{v}' for k,v in x.items()) or 'none'
  lines.append(f"| {d['defect_id']} | {d['round']} | {fmt(d['state_counts'])} | {fmt(d['classification_counts'])} | {fmt(d['copy_shape_counts'])} |")
 lines+=['','## Copy-shape limitation','',doc['copy_shape_semantics']['exemplar_limitation'],'']
 return '\n'.join(lines)

def main():
 p=argparse.ArgumentParser(description='build digest-checked iteration-2 round transition matrix')
 p.add_argument('--round',action='append',required=True,help='LABEL=PATH, repeat in round order')
 p.add_argument('--json-output',type=Path,required=True)
 p.add_argument('--markdown-output',type=Path)
 a=p.parse_args()
 rounds=[]
 for x in a.round:
  label,sep,path=x.partition('=')
  if not sep or not label:print('bad --round '+x,file=sys.stderr);return 2
  rounds.append(read_round(Path(path),label))
 doc=build(rounds);out=canon(doc);a.json_output.parent.mkdir(parents=True,exist_ok=True);a.json_output.write_bytes(out+b'\n')
 if a.markdown_output:a.markdown_output.parent.mkdir(parents=True,exist_ok=True);a.markdown_output.write_text(render(doc))
 print(json.dumps({'status':'generated','rows':len(doc['row_lineage']),'rounds':len(doc['rounds']),'sha256':sha(out+b'\n'),'byte_count':len(out+b'\n')},sort_keys=True))
 return 0
if __name__=='__main__':
 try:sys.exit(main())
 except (ValueError,TypeError) as e:print('transition matrix input invalid: '+str(e),file=sys.stderr);sys.exit(2)
