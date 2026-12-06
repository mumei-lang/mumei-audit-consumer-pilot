#!/usr/bin/env python3
import argparse,hashlib,json,re,tarfile
from pathlib import Path
S='mumei-audit-consumer-pilot.specimen1713-recheck/v0';R=Path('evidence/specimen-1713-recheck')
def strict_bytes(b):
 def hook(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(b.decode(),object_pairs_hook=hook)
def strict(p):return strict_bytes(p.read_bytes())
def sha(b):return hashlib.sha256(b).hexdigest()
def exact(a,b):
 if type(a) is not type(b):return False
 if isinstance(a,dict):return a.keys()==b.keys() and all(exact(a[k],b[k]) for k in a)
 if isinstance(a,list):return len(a)==len(b) and all(exact(x,y) for x,y in zip(a,b))
 return a==b
EXPECTED={
'go-01-inventory-api':(6,11,0),'go-02-logscan-cli':(4,10,0),'go-03-auth-gateway':(4,11,0),
'py-01-expense-tracker':(4,11,0),'py-02-report-cli':(2,9,0),'py-03-ledger-api':(0,10,0),'py-04-doc-vault':(2,11,0),
'rs-01-bank-core':(4,12,0),'rs-02-kv-server':(2,11,0),'rs-03-matrix-tool':(1,11,0),
'sol-01-token-vault':(5,10,1),'sol-02-auction':(4,11,0),'sol-03-staking-rewards':(6,10,0),
'ts-01-task-board':(1,12,0),'ts-02-url-shortener':(3,11,0),'ts-03-invoice-cli':(2,10,0)}
def compute(repo):
 root=repo/R;problems=[];pin={}
 for line in (root/'CONSUMER_PINLIST.sha256').read_text().splitlines():
  h,b,rel=line.split(maxsplit=2)
  if rel in pin:problems.append('duplicate consumer pinlist entry '+rel)
  pin[rel]=(h,int(b))
 actual={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p.name!='CONSUMER_PINLIST.sha256'}
 if set(pin)!=actual:problems.append('consumer pinlist file set mismatch')
 for rel,(h,b) in pin.items():
  q=root/rel
  if not q.is_file() or sha(q.read_bytes())!=h or len(q.read_bytes())!=b:problems.append('consumer pinlist mismatch '+rel)
 raw=(root/'post-1711-specimen-measurement.tar.gz').read_bytes();files={}
 with tarfile.open(root/'post-1711-specimen-measurement.tar.gz','r:gz') as t:
  for m in t:
   if m.isfile():files[m.name]=t.extractfile(m).read()
 man=strict_bytes(files['specimen1711-evidence/artifact-hashes.json']);entries=man.get('artifacts') if isinstance(man,dict) else None;mism=[];count=0
 if not isinstance(entries,list):mism.append('manifest artifacts malformed')
 else:
  for e in entries:
   count+=1;rel=e.get('path') if isinstance(e,dict) else None;b=files.get(f'specimen1711-evidence/{rel}')
   if b is None or sha(b)!=e.get('sha256') or len(b)!=e.get('bytes'):mism.append(str(rel))
 meta=strict_bytes(files['specimen1711-evidence/meta.json']);runlog=files['specimen1711-evidence/run.log'].decode();rows={};total_detected=total_defects=0
 for spec in meta.get('specimens',[]):
  prefix=f'specimen1711-evidence/specimens/{spec}';cov=strict_bytes(files[prefix+'/audit/coverage.json']);defdoc=strict_bytes(files[prefix+'/DEFECTS.json']);audit=strict_bytes(files[prefix+'/audit/audit.json']);fixed_audit=strict_bytes(files[prefix+'/audit/fixed/audit.json'])
  defects=cov.get('defects') or [];status_counts={s:sum(1 for d in defects if d.get('status')==s) for s in ('detected','function_flagged','missed')};counts=cov.get('counts') or {}
  recompute_ok=(counts.get('total')==len(defects)==len(defdoc.get('defects') or []) and counts.get('detected')==status_counts['detected'] and counts.get('function_flagged')==status_counts['function_flagged'] and counts.get('missed')==status_counts['missed'] and counts.get('total')==sum(status_counts.values()))
  fixed=cov.get('fixed') or {};name=cov.get('specimen');row={'detected':counts.get('detected'),'total':counts.get('total'),'fixed_false_alarms':fixed.get('false_alarms'),'function_flagged':counts.get('function_flagged'),'missed':counts.get('missed'),'findings':len(audit.get('findings') or []),'fixed_findings':len(fixed_audit.get('findings') or []),'audit_exit_zero':cov.get('audit_exit_code')==0,'markdown_exit_zero':cov.get('audit_markdown_exit_code')==0,'counts_recompute':recompute_ok,'fixed_counts_recompute':fixed.get('finding_counts',{}).get('total')==len(fixed.get('findings') or [])}
  rows[name]=row;total_detected+=row['detected'] or 0;total_defects+=row['total'] or 0
 expected_ok=True;log_ok=True
 for name,(det,tot,fa) in EXPECTED.items():
  r=rows.get(name,{})
  if (r.get('detected'),r.get('total'),r.get('fixed_false_alarms'))!=(det,tot,fa):expected_ok=False
  pat=rf'^{re.escape(name)}: {det}/{tot} detected, .*fixed: {fa} false alarms,'
  if not re.search(pat,runlog,re.M):log_ok=False
 internal_ok=count==115 and not mism
 table_ok=expected_ok and total_detected==50 and total_defects==171 and all(r['counts_recompute'] and r['fixed_counts_recompute'] and r['audit_exit_zero'] and r['markdown_exit_zero'] for r in rows.values())
 inv={'internal_entries':count,'internal_mismatches':mism,'archive_sha256_match':sha(raw)=='58f643e49339c42fe490df6bcdbf360295cbe94713074adfdd008c5024dd8dae','archive_bytes_match':len(raw)==283765,'internal_manifest_sha256_match':sha(files['specimen1711-evidence/artifact-hashes.json'])=='2e82481e63c9c1ed8bd131e7ad827e04c37251f7eaeba3a27d4cd0c2ee726959','internal_manifest_bytes_match':len(files['specimen1711-evidence/artifact-hashes.json'])==21399,'specimen_count':len(rows),'detected_total':total_detected,'defect_total':total_defects,'runlog_match':log_ok,'table_match':table_ok}
 if mism or not all(v for k,v in inv.items() if k.endswith('_match') or k in {'runlog_match','table_match'}) or not internal_ok:problems.append('specimen1713 evidence mismatch')
 patch=(root/'agent-1713.patch').read_bytes();result={'schema':S,'producer_patch':{'merge_commit':'18add61350bc60ef8fd92b075efd32437dfb7f3a','sha256':sha(patch),'bytes':len(patch)},'inventory':inv,'rows':rows,'boundary':'independent byte and scoreboard-consistency recomputation only; never correctness, adequacy, precision, recall, false-alarm-zero, defect absence, implementation correctness, approval, productivity, or outcome-quality evidence'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.specimen1713-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':e['inventory'],'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
