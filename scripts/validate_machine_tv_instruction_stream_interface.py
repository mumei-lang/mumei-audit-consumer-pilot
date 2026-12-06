#!/usr/bin/env python3
import argparse,json
from pathlib import Path
S='mumei-audit-consumer-pilot.machine-tv-instruction-stream-interface/v0';OUT='mumei-audit-consumer-pilot.machine-tv-instruction-stream-interface-validation/v0'
ROOT={'schema','producer_artifact','interface_contract','boundary'};PA={'expected_schema','path','state','reason'};IC={'required_top_level_keys','optional_top_level_keys','closed_comparison_outcomes','producer_code_execution','semantics_comparison'}
REQ=['schema','version','object_digest','byte_window','isa_profile','instructions','outside_profile_reasons','boundary'];OPT=['symbol_identity'];OUTCOMES=['agree','diverge','unknown','outside_profile','decode_failure']
def strict(p):
 def pairs(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError('non-finite')))
def validate(repo,p):
 pr=[]
 try:d=strict(p)
 except Exception:return out(pr+['strict json unreadable'])
 if set(d)!=ROOT:pr.append('exact root keys violation')
 if d.get('schema')!=S:pr.append('schema mismatch')
 pa=d.get('producer_artifact');ic=d.get('interface_contract')
 if not isinstance(pa,dict) or set(pa)!=PA:pr.append('producer artifact exact keys violation');pa={}
 if not isinstance(ic,dict) or set(ic)!=IC:pr.append('interface contract exact keys violation');ic={}
 if ic.get('required_top_level_keys')!=REQ:pr.append('required interface keys mismatch')
 if ic.get('optional_top_level_keys')!=OPT:pr.append('optional interface keys mismatch')
 if ic.get('closed_comparison_outcomes')!=OUTCOMES:pr.append('comparison outcome vocabulary mismatch')
 if ic.get('producer_code_execution')!='prohibited':pr.append('producer code execution must be prohibited')
 if ic.get('semantics_comparison')!='outside_initial_scope':pr.append('semantics comparison must remain outside initial scope')
 path=pa.get('path')
 safe=isinstance(path,str) and path and not Path(path).is_absolute() and '..' not in Path(path).parts
 if not safe:pr.append('producer artifact path unsafe')
 exists=bool(safe and (repo/path).is_file())
 if pa.get('expected_schema')!='machine-tv-instruction-stream/v0':pr.append('expected producer schema mismatch')
 if not exists:
  if pa.get('state')!='not_established' or 'absent' not in pa.get('reason',''):pr.append('absent producer artifact must be explicit not_established')
 else:
  pr.append('producer artifact presence is outside this not_established interface lane until separately vendored')
 b=d.get('boundary','')
 if 'not_established' not in b or 'never correctness' not in b or 'semantic equivalence' not in b:pr.append('boundary insufficient')
 return out(pr,{'producer_artifact_present':exists,'producer_stream_state':pa.get('state')})
def out(pr,inv=None):
 r={'schema':OUT,'outcome':'verified' if not pr else 'not_established','problems':pr,'boundary':'interface availability structure only; never correctness, translation correctness, hardware equivalence, semantic equivalence, defect absence, approval, or outcome-quality evidence'}
 if inv:r['inventory']=inv
 return r
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
