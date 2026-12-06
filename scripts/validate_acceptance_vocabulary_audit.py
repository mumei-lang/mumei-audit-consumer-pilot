#!/usr/bin/env python3
"""Root-scoped acceptance-vocabulary audit inventory.

Only a root `outcome` is treated as consumer acceptance vocabulary. Root
`status`/`state`/`decision`/`verdict` fields are inventoried as producer or
process payload, never canonicalized as acceptance verdicts. Historical bytes
are never rewritten.
"""
import argparse,hashlib,json
from pathlib import Path
SCHEMA='mumei-audit-consumer-pilot.acceptance-vocabulary-audit/v0'
def strict(p):
 def hook(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=hook)
def scan(root):
 profile=strict(root/'profiles/acceptance-vocabulary-taxonomy/v0.json')
 acc=set(profile['acceptance_tokens']);aliases=profile['aliases'];legacy=profile['legacy_domain_outcome_tokens'];payload_keys=set(profile['payload_or_process_keys'])
 rows=[];problems=[];non_json=[]
 files=sorted(list((root/'metrics').rglob('*.json'))+list((root/'evidence').rglob('*.json'))+list((root/'profiles').rglob('*.json')))
 for p in files:
  rel=str(p.relative_to(root))
  try:d=strict(p)
  except Exception:
   if any(rel.startswith(x) for x in profile['non_json_fixture_prefixes']):non_json.append(rel)
   else:problems.append(rel+': strict json unreadable')
   continue
  if not isinstance(d,dict):continue
  row={'file':rel,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'byte_count':len(p.read_bytes()),'acceptance':None,'payload_or_process':[]}
  if isinstance(d.get('outcome'),str):
   t=d['outcome']
   if t in acc:c='acceptance_canonical';target=None
   elif t in aliases:c='acceptance_alias';target=aliases[t]
   elif t in legacy:c='legacy_domain_outcome';target=None
   else:c='unclassified_outcome';target=None;problems.append(rel+': unclassified root outcome '+t)
   row['acceptance']={'token':t,'classification':c,'canonical_target':target}
  for k in sorted(payload_keys):
   if isinstance(d.get(k),str):
    t=d[k];family='process_status' if t in profile['process_status_tokens'] else 'producer_or_domain_payload'
    row['payload_or_process'].append({'key':k,'token':t,'family':family})
  if row['acceptance'] or row['payload_or_process']:rows.append(row)
 counts={'files_scanned':len(files),'files_with_root_vocabulary':len(rows),'non_json_fixture_files':len(non_json),'acceptance_canonical':0,'acceptance_alias':0,'legacy_domain_outcome':0,'unclassified_outcome':0,'payload_or_process_entries':0}
 token_counts={}
 for r in rows:
  if r['acceptance']:
   cl=r['acceptance']['classification'];counts[cl]+=1;t=r['acceptance']['token'];token_counts[t]=token_counts.get(t,0)+1
  counts['payload_or_process_entries']+=len(r['payload_or_process'])
 return {'schema':SCHEMA,'profile':'profiles/acceptance-vocabulary-taxonomy/v0.json','surface':'consumer-pilot metrics/evidence/profiles','root_scope':'root outcome is acceptance vocabulary; root status/state/decision/verdict are payload/process inventory only','historical_rewrite':'prohibited','counts':counts,'outcome_token_counts':token_counts,'non_json_fixture_files':non_json,'rows':rows,'external_surfaces':{'mumei-demo evidence pack':{'status':'not_established','reason':'generated pack bytes are not yet vendored with a versioned producer pin in this audit surface'},'release artifact':{'status':'not_established','reason':'release artifact machine-readable acceptance surface is not yet vendored with a versioned producer pin in this audit surface'}},'boundary':'vocabulary audit inventory only; payload/process statuses are evidence data rather than acceptance verdicts; never semantic equivalence, correctness, adequacy, approval, operational success, or outcome-quality evidence'},problems
def validate(repo,artifact):
 problems=[]
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:e,ip=scan(repo)
 except Exception as x:return {'outcome':'not_established','problems':['scan failed: '+type(x).__name__]}
 problems.extend(ip)
 if json.dumps(d,sort_keys=True,separators=(',',':'))!=json.dumps(e,sort_keys=True,separators=(',',':')):problems.append('independent audit recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.acceptance-vocabulary-audit-validation/v0','outcome':'verified' if not problems else 'not_established','problems':problems,'inventory':e['counts'],'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();r=validate(a.repo,a.artifact);print(json.dumps(r,sort_keys=True));return 1 if r['problems'] else 0
if __name__=='__main__':raise SystemExit(main())
