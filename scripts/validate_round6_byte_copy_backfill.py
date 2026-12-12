#!/usr/bin/env python3
import argparse,hashlib,json,re
from pathlib import Path
try:
 import evidence_containment as ec
except ImportError:
 import sys as _sysc
 _sysc.path.insert(0,str(Path(__file__).resolve().parent))
 import evidence_containment as ec
S='mumei-audit-consumer-pilot.round6-byte-copy-backfill/v0';OUT='mumei-audit-consumer-pilot.round6-byte-copy-backfill-validation/v0'
ROUND6_TREE='evidence/iteration2-real-bundles/round6'
ROOT_KEYS={'schema','policy','rows','aggregate','boundary'};ROW_KEYS={'row_id','cohort','candidate','prompt','byte_copy'};PIN_KEYS={'path','sha256','byte_count'};AGG_KEYS={'measured_rows','byte_copy_count','rate'}
def strict(path):
 def pairs(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(path.read_text(),object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError('non-finite')))
def sha(p):
 b=p.read_bytes();return hashlib.sha256(b).hexdigest(),len(b)
def pin(root,x,label,pr):
 if not isinstance(x,dict) or set(x)!=PIN_KEYS:pr.append(f'{label}: exact pin keys violation');return None
 rp=ec.pin_read_problems(root,x['path'])
 if rp:pr.extend(f'{label}: {m}' for m in rp);return None
 p=root/x['path']
 if not p.is_file():pr.append(f'{label}: pinned file missing');return None
 h,n=sha(p)
 if h!=x['sha256'] or n!=x['byte_count']:pr.append(f'{label}: digest/byte-count mismatch');return None
 return p
def measured(repo):
 rows=[]
 for cohort in ('training','held_out','auxiliary','confirmatory'):
  p=repo/'evidence/iteration2-real-bundles/round6'/f'report.{cohort}.json'
  if not p.exists():continue
  for r in json.loads(p.read_text()).get('rows',[]):
   k=r.get('cohort_key') or {};rows.append((f"{k.get('id')}/run{k.get('run')}",cohort,r))
 return rows
def generation_chain(repo):
 try:
  d=json.loads((repo/'evidence/iteration2-real-bundles/round6/generation_evidence.json').read_text())
  out={}
  for x in d.get('row_artifact_chain',[]):
   k=x.get('cohort_key') or {};out[f"{k.get('id')}/run{k.get('run')}"]=x
  return out
 except Exception:return {}

def validate(repo,p):
 pr=[]
 # whole-tree hard-stop pregate on the closed round6 measurement bundle:
 # contamination means zero bytes beneath the tree are ever read — the
 # fixed report/generation reads and every dynamic candidate/prompt pin
 # read all resolve inside this tree, so validation hard-stops here first.
 if ec.bundle_entry_gate(repo/ROUND6_TREE,'round6 evidence tree',pr):
  return out(pr)
 try:d=strict(p)
 except Exception:pr.append('strict json unreadable');return out(pr)
 if set(d)!=ROOT_KEYS:pr.append('exact root keys violation')
 if d.get('schema')!=S:pr.append('schema mismatch')
 if d.get('policy')!='byte_expression_identity_only':pr.append('byte-expression-only policy required')
 exp=measured(repo);chain=generation_chain(repo)
 xs=d.get('rows',[])
 if not isinstance(xs,list):pr.append('rows list required');xs=[]
 if sorted(x.get('row_id') for x in xs if isinstance(x,dict))!=sorted(x[0] for x in exp):pr.append('row coverage mismatch')
 byid={x.get('row_id'):x for x in xs if isinstance(x,dict)}
 copies=0
 for rid,cohort,report_row in exp:
  x=byid.get(rid);label=f'rows[{rid}]'
  if not isinstance(x,dict) or set(x)!=ROW_KEYS:pr.append(f'{label}: exact row keys violation');continue
  if x['cohort']!=cohort:pr.append(f'{label}: cohort mismatch')
  cp=pin(repo,x['candidate'],label+'.candidate',pr);pp=pin(repo,x['prompt'],label+'.prompt',pr)
  if cp is None or pp is None:continue
  try:
   cand=strict(cp)
   m=re.search(r'CASE_METADATA_JSON_BEGIN\n(.*?)\nCASE_METADATA_JSON_END',pp.read_text(),re.S)
   if not m:raise ValueError('metadata block missing')
   meta=json.loads(m.group(1))
   key=report_row.get('cohort_key') or {}
   if meta.get('id')!=key.get('id') or meta.get('run')!=key.get('run') or cand.get('atom')!=meta.get('function'):raise ValueError('row metadata mismatch')
   ref=(report_row.get('candidate_artifact') or {}).get('sha256')
   if not ref or ref!=x['candidate']['sha256']:raise ValueError('candidate pin does not match report')
   cx=chain.get(rid)
   if not cx or cx.get('candidate_sha256')!=x['candidate']['sha256'] or cx.get('prompt_sha256')!=x['prompt']['sha256']:raise ValueError('generation-evidence artifact chain mismatch')
   got=cand.get('ensures','').encode('utf-8')==meta.get('ensures','').encode('utf-8')
  except Exception as e:pr.append(f'{label}: independent recomputation failed: {e.__class__.__name__}');continue
  if x['byte_copy'] is not got:pr.append(f'{label}: byte_copy mismatch recomputed={got}')
  copies+=bool(got)
 total=len(exp);rate=copies/total if total else 0
 a=d.get('aggregate')
 if not isinstance(a,dict) or set(a)!=AGG_KEYS:pr.append('aggregate exact keys violation')
 elif a.get('measured_rows')!=total or a.get('byte_copy_count')!=copies or a.get('rate')!=rate:pr.append('aggregate does not independently recompute')
 b=d.get('boundary','')
 if 'never copy intent' not in b or 'never' not in b or 'semantic equivalence' not in b:pr.append('boundary insufficient')
 return out(pr,{'measured_rows':total,'byte_copy_count':copies,'rate':rate})
def out(pr,inv=None):
 r={'schema':OUT,'outcome':'verified' if not pr else 'not_established','problems':pr,'boundary':'byte-expression identity linkage only; never copy intent, correctness, semantic equivalence, measurement truth, defect presence, approval, or outcome quality'}
 if inv:r['inventory']=inv
 return r
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
