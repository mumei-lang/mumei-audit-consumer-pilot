#!/usr/bin/env python3
import argparse
import hashlib
import json
from pathlib import Path

from scripts.validate_fresh_adopter_path import validate as validate_fresh
from scripts.validate_golden_path import validate as validate_golden

S='mumei-audit-consumer-pilot.golden-path-crosscheck/v0';OUT='mumei-audit-consumer-pilot.golden-path-crosscheck-validation/v0'
KEYS={'schema','golden_path','fresh_adopter_path','source_fixture','evidence_root','artifact_index','decision_record','boundary'}
def load(p):
 try:return json.loads(p.read_text())
 except Exception:return None
try:
    from scripts.evidence_containment import bundle_entry_gate as _bundle_entry_gate
    from scripts.evidence_containment import pin_read_problems as _pin_read_problems
    from scripts.evidence_containment import strict_relpath as _strict_relpath
except ModuleNotFoundError:  # direct script execution
    from evidence_containment import bundle_entry_gate as _bundle_entry_gate
    from evidence_containment import pin_read_problems as _pin_read_problems
    from evidence_containment import strict_relpath as _strict_relpath
def safe(x):
    """Canonical containment validation lives in evidence_containment: strict
    normalized POSIX relpaths only — traversal, backslash, drive, dot and
    non-normalized carriers are rejected, never repaired."""
    return _strict_relpath(x) is not None
def sha(p):
 b=p.read_bytes();return hashlib.sha256(b).hexdigest(),len(b)
def validate(repo,p):
 pr=[]
 d=load(p)
 if not isinstance(d,dict):return out(pr+['artifact unreadable'])
 if set(d)!=KEYS:pr.append('exact root keys violation')
 if d.get('schema')!=S:pr.append('schema mismatch')
 refs=['golden_path','fresh_adopter_path','source_fixture','evidence_root','artifact_index','decision_record']
 if any(not safe(d.get(k)) for k in refs):pr.append('unsafe reference path');return out(pr)
 gp=repo/d['golden_path'];fp=repo/d['fresh_adopter_path'];sf=repo/d['source_fixture']
 refclose=[]
 for k in ('golden_path','fresh_adopter_path','source_fixture'):
  refclose.extend(_pin_read_problems(repo,d[k]))
 if refclose:pr.extend(refclose);return out(pr)
 gv=validate_golden(repo,gp);fv=validate_fresh(repo,fp)
 if gv.get('outcome')!='verified':pr.append('golden path interface validator not verified')
 if fv.get('outcome')!='verified':pr.append('fresh-adopter interface validator not verified')
 g=load(gp);f=load(fp);c=load(sf)
 if not all(isinstance(x,dict) for x in (g,f,c)):pr.append('referenced fixtures unreadable');return out(pr)
 if f.get('golden_path')!=d['golden_path'] or f.get('clean_fixture')!=d['source_fixture'] or g.get('source_fixture')!=d['source_fixture']:pr.append('fixture reference chain mismatch')
 if g.get('step_order')!=f.get('required_step_order'):pr.append('golden/fresh step-order interface mismatch')
 if c.get('evidence_root')!=d['evidence_root'] or c.get('artifact_index_path')!=d['artifact_index']:pr.append('fixture evidence-root interface mismatch')
 if set(c.get('declared_deviations',[]))!=set(f.get('prohibited_deviations',[])):pr.append('deviation vocabulary mismatch')
 root=repo/d['evidence_root']
 if _bundle_entry_gate(root,'golden-path-crosscheck evidence',pr):return out(pr)
 xref=[]
 for k in ('artifact_index','decision_record'):
  xref.extend(_pin_read_problems(root,d[k]))
 if xref:pr.extend(xref);return out(pr)
 idx=load(root/d['artifact_index']);noise=load(root/d['decision_record'])
 if not isinstance(idx,dict) or not isinstance(noise,dict):pr.append('artifact index or decision record unreadable');return out(pr)
 files={x.get('path'):x for x in idx.get('files',[]) if isinstance(x,dict)}
 missing=[]
 for rel in c.get('required_records',[]):
  if not safe(rel):
   pr.append(f'required record path is not a strict contained POSIX relpath: {rel!r}')
   continue
  rp=_pin_read_problems(root,rel)
  if rp:
   pr.extend(rp);continue
  path=root/rel;x=files.get(rel)
  if not path.is_file() or not isinstance(x,dict):missing.append(rel);continue
  h,n=sha(path)
  if h!=x.get('sha256') or n!=x.get('byte_count'):pr.append(f'{rel}: digest-index mismatch')
 if missing:pr.append('required records missing from artifact index/filesystem: '+','.join(sorted(missing)))
 decisions={x.get('criterion'):(x.get('result') or {}).get('decision') for x in noise.get('results',[]) if isinstance(x,dict)}
 if set(decisions)!=set(f'C{i}' for i in range(1,8)):pr.append('decision record must cover C1-C7 exactly')
 if {k for k,v in decisions.items() if v=='established'}!=set(c.get('established_criteria',[])):pr.append('established criteria interface mismatch')
 if {k for k,v in decisions.items() if v=='not-measurable'}!=set(c.get('not_measurable_criteria',[])):pr.append('not-measurable criteria interface mismatch')
 if any(v not in {'established','not-measurable'} for v in decisions.values()):pr.append('unexpected decision vocabulary')
 if 'never correctness' not in d.get('boundary','') or 'interface consistency' not in d.get('boundary',''):pr.append('boundary insufficient')
 return out(pr,{'required_records_checked':len(c.get('required_records',[])),'criteria_checked':len(decisions)})
def out(pr,inv=None):
 r={'schema':OUT,'outcome':'verified' if not pr else 'not_established','problems':pr,'boundary':'cross-fixture interface consistency only; never correctness, adequacy, approval, adoption success, productivity, semantic equivalence, lane reliability, operational success, or outcome-quality evidence'}
 if inv:r['inventory']=inv
 return r
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
