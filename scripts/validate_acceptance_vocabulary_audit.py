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
PIN='evidence/demo-evidence-pack/v0/PINNED_SOURCE.json'
PACK='evidence/demo-evidence-pack/v0/pack'
def strict(p):
 def hook(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=hook)
def canonical_json(d):return json.dumps(d,sort_keys=True,separators=(',',':'))
def outcome_class(t,acc,aliases,legacy):
 if t in acc:return 'acceptance_canonical',None
 if t in aliases:return 'acceptance_alias',aliases[t]
 if t in legacy:return 'legacy_domain_outcome',None
 return 'unclassified_outcome',None
def payload_entries(x,payload_keys,domain_payload_keys,process_tokens,path=''):
 out=[]
 if isinstance(x,dict):
  for k in sorted(x):
   v=x[k]
   exact=k in payload_keys
   domain=k in domain_payload_keys
   if (exact or domain) and isinstance(v,str):
    family='process_status' if exact and v in process_tokens else 'producer_or_domain_payload'
    out.append({'path':path+'/'+k,'key':k,'token':v,'family':family,'key_scope':'generic_payload_key' if exact else 'domain_payload_key'})
   out.extend(payload_entries(v,payload_keys,domain_payload_keys,process_tokens,path+'/'+k))
 elif isinstance(x,list):
  for i,v in enumerate(x):out.extend(payload_entries(v,payload_keys,domain_payload_keys,process_tokens,path+f'[{i}]'))
 return out
def demo_evidence_pack_surface(root,profile):
 missing={'status':'not_established','reason':'generated pack bytes are not yet vendored with a versioned producer pin in this audit surface'}
 pin_path=root/PIN;pack=root/PACK
 if not pin_path.exists() or not pack.is_dir():return missing,[]
 problems=[]
 try:pin=strict(pin_path)
 except Exception:
  return {'status':'not_established','reason':'pin is not strict unique-key JSON'},[PIN+': strict json unreadable']
 acc=set(profile['acceptance_tokens']);aliases=profile['aliases'];legacy=profile['legacy_domain_outcome_tokens'];payload_keys=set(profile['payload_or_process_keys']);domain_payload_keys=set(profile.get('domain_payload_or_process_keys',[]));process_tokens=set(profile['process_status_tokens'])
 if pin.get('schema')!='mumei-audit-consumer-pilot.demo-evidence-pack-pin/v0':problems.append(PIN+': unexpected schema')
 rows=pin.get('files')
 if not isinstance(rows,list):rows=[];problems.append(PIN+': files is not a list')
 gen=pin.get('generation')
 if not isinstance(gen,dict) or not all(isinstance(gen.get(k),str) and len(gen[k])==40 for k in ('mumei_demo_commit','mumei_commit','mumei_agent_commit')):problems.append(PIN+': generation commit pins missing or malformed')
 expected={};seen=set()
 for row in rows:
  if not isinstance(row,dict) or not isinstance(row.get('path'),str):problems.append(PIN+': malformed file row');continue
  if row['path'] in seen:problems.append(PIN+': duplicate file row '+row['path'])
  seen.add(row['path']);expected[row['path']]=row
 actual={str(p.relative_to(pack)):p for p in pack.rglob('*') if p.is_file()}
 for rel in sorted(set(expected)-set(actual)):problems.append(PIN+': missing vendored file '+rel)
 for rel in sorted(set(actual)-set(expected)):problems.append(PIN+': unpinned vendored file '+rel)
 for rel in sorted(set(expected)&set(actual)):
  b=actual[rel].read_bytes();row=expected[rel]
  if row.get('sha256')!=hashlib.sha256(b).hexdigest():problems.append(PIN+': sha256 mismatch '+rel)
  if row.get('byte_count')!=len(b):problems.append(PIN+': byte count mismatch '+rel)
 counts={'acceptance_canonical':0,'acceptance_alias':0,'legacy_domain_outcome':0,'unclassified_outcome':0}
 token_counts={};payload=[];unreadable=[];json_files=[]
 for rel,p in sorted(actual.items()):
  if p.suffix not in {'.json','.sarif'}:continue
  json_files.append(rel)
  try:d=strict(p)
  except Exception:unreadable.append(rel);problems.append(str(Path(PACK)/rel)+': strict json unreadable');continue
  if isinstance(d,dict) and isinstance(d.get('outcome'),str):
   t=d['outcome'];c,target=outcome_class(t,acc,aliases,legacy);counts[c]+=1;token_counts[t]=token_counts.get(t,0)+1
   if c=='unclassified_outcome':problems.append(str(Path(PACK)/rel)+': unclassified root outcome '+t)
  payload.extend(dict(file=rel,**x) for x in payload_entries(d,payload_keys,domain_payload_keys,process_tokens))
 payload_token_counts={}
 for x in payload:payload_token_counts[x['token']]=payload_token_counts.get(x['token'],0)+1
 canonical=[];companion=[];incidental=[];manifest_schema=None;generated_dir=None
 try:
  manifest=strict(pack/'manifest.json');manifest_schema=manifest.get('schema')
  canonical=sorted(x for x in manifest.get('artifact_paths',[]) if isinstance(x,str) and (x.endswith('.json') or x.endswith('.sarif')))
  generated_dir=(manifest.get('migration_execution') or {}).get('generated_artifacts_dir')
 except Exception:pass
 for rel in json_files:
  if rel in canonical:continue
  if generated_dir and rel.startswith(str(generated_dir).rstrip('/')+'/'):companion.append(rel)
  else:incidental.append(rel)
 status='established' if not problems else 'not_established'
 pin_bytes=pin_path.read_bytes()
 return {'status':status,'pin':PIN,'pin_sha256':hashlib.sha256(pin_bytes).hexdigest(),'pin_byte_count':len(pin_bytes),'scope':'byte-for-byte vendored deterministic CI evidence pack reference fixture; status here means only that the vocabulary audit surface binding is established','generation':pin.get('generation'),'files_pinned':len(expected),'json_files_scanned':len(json_files),'strict_json_unreadable_files':unreadable,'root_acceptance_outcome_counts':counts,'root_acceptance_outcome_token_counts':token_counts,'payload_or_process_recursive_entries':payload,'payload_or_process_token_counts':payload_token_counts,'manifest_schema':manifest_schema,'canonical_json_files':canonical,'companion_json_files':sorted(companion),'incidental_json_files':sorted(incidental),'boundary':'payload/process statuses are evidence data, not consumer acceptance verdicts; this fixture pack is not production outcome evidence, release approval, semantic equivalence, correctness, adequacy, or outcome-quality evidence'},problems
def scan(root):
 profile=strict(root/'profiles/acceptance-vocabulary-taxonomy/v0.json')
 acc=set(profile['acceptance_tokens']);aliases=profile['aliases'];legacy=profile['legacy_domain_outcome_tokens'];payload_keys=set(profile['payload_or_process_keys'])
 rows=[];problems=[];non_json=[]
 files=sorted(list((root/'metrics').rglob('*.json'))+list((root/'evidence').rglob('*.json'))+list((root/'evidence').rglob('*.sarif'))+list((root/'profiles').rglob('*.json')))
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
   t=d['outcome'];c,target=outcome_class(t,acc,aliases,legacy)
   if c=='unclassified_outcome':problems.append(rel+': unclassified root outcome '+t)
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
 demo,surface_problems=demo_evidence_pack_surface(root,profile);problems.extend(surface_problems)
 external={'mumei-demo evidence pack':demo,'release artifact':{'status':'not_established','reason':'release artifact machine-readable acceptance surface is not yet vendored with a versioned producer pin in this audit surface'}}
 return {'schema':SCHEMA,'profile':'profiles/acceptance-vocabulary-taxonomy/v0.json','surface':'consumer-pilot metrics/evidence/profiles','root_scope':'root outcome is acceptance vocabulary; root status/state/decision/verdict are payload/process inventory only','historical_rewrite':'prohibited','counts':counts,'outcome_token_counts':token_counts,'non_json_fixture_files':non_json,'rows':rows,'external_surfaces':external,'boundary':'vocabulary audit inventory only; payload/process statuses are evidence data rather than acceptance verdicts; never semantic equivalence, correctness, adequacy, approval, operational success, or outcome-quality evidence'},problems
def validate(repo,artifact):
 problems=[]
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:e,ip=scan(repo)
 except Exception as x:return {'outcome':'not_established','problems':['scan failed: '+type(x).__name__]}
 problems.extend(ip)
 if canonical_json(d)!=canonical_json(e):problems.append('independent audit recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.acceptance-vocabulary-audit-validation/v0','outcome':'verified' if not problems else 'not_established','problems':problems,'inventory':e['counts'],'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();r=validate(a.repo,a.artifact);print(json.dumps(r,sort_keys=True));return 1 if r['problems'] else 0
if __name__=='__main__':raise SystemExit(main())
