#!/usr/bin/env python3
import argparse,collections,hashlib,json,tarfile
from pathlib import Path
S='mumei-audit-consumer-pilot.lean-phase4-scan-recheck/v0';R=Path('evidence/lean-phase4-scan-recheck');P='2026-12-06-phase4-std-scan'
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
 raw=(root/'phase4-std-scan.tar.gz').read_bytes();files={}
 with tarfile.open(root/'phase4-std-scan.tar.gz','r:gz') as t:
  for m in t:
   if m.isfile() and m.name.startswith(P+'/'):files[m.name[len(P)+1:]]=t.extractfile(m).read()
 sums={}
 for line in files['SHA256SUMS'].decode().splitlines():
  h,rel=line.split(maxsplit=1);sums[rel]=h
 mism=[];extra=[]
 for rel,h in sums.items():
  b=files.get(rel)
  if b is None or sha(b)!=h:mism.append(rel)
 covered=set(sums)|{'SHA256SUMS','README.md','manifest.json','scan.log','structural-audit/structural_axiom_audit.json','structural-audit/MumeiLean_StructuralLemmas_Boolean.audit.log','structural-audit/MumeiLean_StructuralLemmas_Boolean.build.log','structural-negative-control/structural_axiom_audit.json'}
 for rel in files:
  if rel not in covered:extra.append(rel)
 required_meta={"SHA256SUMS","README.md","manifest.json","scan.log","structural-audit/structural_axiom_audit.json","structural-audit/MumeiLean_StructuralLemmas_Boolean.audit.log","structural-audit/MumeiLean_StructuralLemmas_Boolean.build.log","structural-negative-control/structural_axiom_audit.json"}
 missing_meta=sorted(required_meta-set(files))
 if missing_meta or mism or extra or len(sums)!=127:problems.append('raw evidence digest inventory mismatch')
 man=strict_bytes(files['manifest.json']);mods=man['modules'];aggregate={'modules':len(mods),'atoms':0,'statuses':collections.Counter(),'z3_results':collections.Counter(),'module_mismatches':[]}
 for m in mods:
  rel=m['cert'];b=files.get(rel);cert=None
  if b is not None:
   try:cert=strict_bytes(b)
   except Exception:cert=None
  if b is None or cert is None or cert.get('file')!=m['module'] or sha(b)!=m['cert_pins']['sha256'] or len(b)!=m['cert_pins']['bytes']:
   aggregate['module_mismatches'].append(m['module']+':cert-pin');continue
  st=collections.Counter(a.get('status') for a in cert.get('atoms',[]));z3=collections.Counter(a.get('z3_check_result') for a in cert.get('atoms',[]))
  aggregate['atoms']+=len(cert.get('atoms',[]));aggregate['statuses'].update(st);aggregate['z3_results'].update(z3)
  if dict((k,v) for k,v in st.items() if v)!=m['statuses'] or dict((k,v) for k,v in z3.items() if v)!=m['z3_results'] or len(cert.get('atoms',[]))!=sum(m['statuses'].values()):aggregate['module_mismatches'].append(m['module']+':counts')
 totals={'modules':len(mods),'atoms':aggregate['atoms'],'statuses':dict(sorted(aggregate['statuses'].items())),'z3_results':dict(sorted(aggregate['z3_results'].items())),'module_mismatches':aggregate['module_mismatches'],'manifest_totals_match':len(mods)==man['total_modules'] and aggregate['atoms']==man['total_atoms'] and dict(sorted(aggregate['statuses'].items()))==man['total_statuses'] and dict(sorted(aggregate['z3_results'].items()))==man['total_z3_results']}
 if not totals['manifest_totals_match'] or aggregate['module_mismatches']:problems.append('scan manifest aggregate mismatch')
 def audit(path):
  x=strict_bytes(files[path]);rs=x['results'];return {'entries':len(rs),'passed':sum(r.get('status')=='passed' for r in rs.values()),'all_axioms_propext':all(r.get('axioms')==['propext'] for r in rs.values()),'all_axioms_empty':all(r.get('axioms')==[] for r in rs.values()),'disallowed_empty':all(r.get('disallowed')==[] for r in rs.values()),'problems':x.get('problems'),'names':sorted(rs)}
 live=audit('structural-audit/structural_axiom_audit.json');neg=audit('structural-negative-control/structural_axiom_audit.json')
 audit_result={'live':live,'negative_control':neg,'live_exact_8_propext':live['entries']==8 and live['passed']==8 and live['all_axioms_propext'] and live['disallowed_empty'] and not live['problems'],'negative_exact_8_empty':neg['entries']==8 and neg['passed']==8 and neg['all_axioms_empty'] and neg['disallowed_empty'] and not neg['problems'],'separation':live['names']==neg['names'] and live['all_axioms_propext'] and neg['all_axioms_empty']}
 if not audit_result['live_exact_8_propext'] or not audit_result['negative_exact_8_empty'] or not audit_result['separation']:problems.append('structural axiom audit mismatch')
 patch=(root/'lean-180.patch').read_bytes();result={'schema':S,'producer_patch':{'merge_commit':'5df3cfb04a4c73e474fa3ebc15dd0af9802eb41a','sha256':sha(patch),'bytes':len(patch)},'archive':{'sha256':sha(raw),'bytes':len(raw),'sha256sums_entries':len(sums),'digest_mismatches':mism,'unexpected_entries':extra},'scan_totals':totals,'structural_axiom_audit':audit_result,'boundary':'independent byte and aggregate recomputation only; never semantic correctness, proof adequacy, scanner exhaustiveness, correctness, approval, productivity, or outcome-quality evidence'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.lean-phase4-scan-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'scan_modules':e['scan_totals']['modules'],'scan_atoms':e['scan_totals']['atoms'],'scan_verified':e['scan_totals']['statuses'].get('verified',0),'scan_unknown':e['scan_totals']['statuses'].get('unknown',0),'scan_skipped':e['scan_totals']['statuses'].get('skipped',0),'live_axioms_exact':e['structural_axiom_audit']['live_exact_8_propext'],'negative_control_exact':e['structural_axiom_audit']['negative_exact_8_empty']},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
