#!/usr/bin/env python3
import argparse,hashlib,json,re
from pathlib import Path

try:
 import evidence_containment as ec
except ImportError:
 import sys as _sysc
 _sysc.path.insert(0,str(Path(__file__).resolve().parent))
 import evidence_containment as ec
S='mumei-audit-consumer-pilot.machine-tv-instruction-stream-interface/v0';OUT='mumei-audit-consumer-pilot.machine-tv-instruction-stream-interface-validation/v0'
ROOT={'schema','producer_artifact','interface_contract','boundary'};PA={'expected_schema','path','state','reason','sha256','byte_count','version','object_digest'};IC={'required_top_level_keys','optional_top_level_keys','closed_comparison_outcomes','producer_code_execution','semantics_comparison'}
REQ=['schema','version','object_digest','byte_window','isa_profile','instructions','outside_profile_reasons','boundary'];OPT=['symbol_identity'];OUTCOMES=['agree','diverge','unknown','outside_profile','decode_failure']
HEX=re.compile(r'^[0-9a-f]+$')
def strict(p):
 def pairs(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(p.read_text(),object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError('non-finite')))
def sha(p):
 b=p.read_bytes();return hashlib.sha256(b).hexdigest(),len(b)
def validate_producer_stream(repo,path,declared,pr):
 p=repo/path
 try:d=strict(p)
 except Exception:
  pr.append('producer stream strict json unreadable');return {'stream_schema_valid':False}
 keys=set(d)
 if keys not in (set(REQ),set(REQ+OPT)):pr.append('producer stream exact interface keys violation')
 if d.get('schema')!='machine-tv-instruction-stream/v0':pr.append('producer stream schema mismatch')
 if d.get('version')!=declared.get('version'):pr.append('producer stream version pin mismatch')
 if d.get('object_digest')!=declared.get('object_digest'):pr.append('producer stream object digest pin mismatch')
 bw=d.get('byte_window');ins=d.get('instructions')
 if not isinstance(bw,dict) or not isinstance(ins,list):pr.append('byte window or instructions type violation');return {'stream_schema_valid':False}
 if sorted(bw)!=['byte_count','encoding','section','start_offset']:pr.append('byte window exact keys violation')
 if not isinstance(bw.get('section'),str) or not bw.get('section') or not isinstance(bw.get('encoding'),str) or not bw.get('encoding'):pr.append('byte window text fields invalid')
 if not isinstance(d.get('isa_profile'),str) or not d.get('isa_profile'):pr.append('isa profile text field invalid')
 object_inv={}
 if 'symbol_identity' in d:
  si=d.get('symbol_identity')
  if not isinstance(si,dict) or not {'function','toolchain'}.issubset(si) or not set(si).issubset({'function','toolchain','object_artifact'}) or not all(isinstance(si.get(k),str) and si.get(k) for k in ('function','toolchain')):pr.append('symbol identity shape invalid')
  elif 'object_artifact' in si:
   ref=si.get('object_artifact')
   rp=Path(ref) if isinstance(ref,str) else Path('__invalid__')
   safe=isinstance(ref,str) and ref and not rp.is_absolute() and '..' not in rp.parts
   if safe and ref!=f"objects/{d.get('object_digest')}.o":pr.append('object artifact content-addressed path mismatch');safe=False
   if not safe:pr.append('object artifact path unsafe')
   else:
    # nested object-tree closure (2-layer design): the producer artifact
    # reference is closed at the repo layer above; object artifact refs are
    # closed independently against the producer artifact parent. Ordering is
    # explicit: lexical pre-read closure, then the object-tree gate — object
    # bytes are never read before the tree gate passes.
    parent=(repo/path).parent
    orp=ec.pin_read_problems(parent,ref)
    if orp:
     pr.extend('object artifact closure: '+m for m in orp)
    else:
     objgate=[]
     if ec.bundle_entry_gate(parent/'objects','machine-TV object tree',objgate):
      pr.extend(objgate)
     else:
      op=parent/rp
      if not op.is_file():pr.append('object artifact missing')
      else:
       oh,on=sha(op)
       match=oh==d.get('object_digest')
       if not match:pr.append('object digest recomputation mismatch')
       object_inv={'object_artifact_present':True,'object_byte_count':on,'object_digest_pin':'recomputed_from_vendored_object_bytes' if match else 'recomputed_mismatch_from_vendored_object_bytes'}
 if d.get('version')=='pilot-2' and (not isinstance(d.get('symbol_identity'),dict) or 'object_artifact' not in d['symbol_identity']):pr.append('pilot-2 object artifact reference missing')
 start=bw.get('start_offset');count=bw.get('byte_count')
 if not isinstance(start,int) or start<0 or not isinstance(count,int) or count<=0:pr.append('byte window offsets invalid')
 pos=start if isinstance(start,int) else None;total=0
 for i,x in enumerate(ins):
  if not isinstance(x,dict) or set(x)!={'offset','byte_count','bytes_hex','mnemonic','operands_text'}:pr.append(f'instructions[{i}] exact keys violation');continue
  bc=x.get('byte_count');hx=x.get('bytes_hex')
  if not isinstance(bc,int) or bc<=0 or not isinstance(hx,str) or not HEX.fullmatch(hx) or len(hx)!=bc*2:pr.append(f'instructions[{i}] byte encoding inconsistent')
  else:total+=bc
  if pos is not None and x.get('offset')!=pos:pr.append(f'instructions[{i}] offset not contiguous')
  if isinstance(bc,int) and bc>0 and pos is not None:pos+=bc
  if not isinstance(x.get('mnemonic'),str) or not x.get('mnemonic') or not isinstance(x.get('operands_text'),str):pr.append(f'instructions[{i}] text fields invalid')
 if total!=count:pr.append('byte window reconstruction inconsistent')
 if d.get('outside_profile_reasons')!=[]:pr.append('outside profile reasons not empty')
 b=d.get('boundary','')
 for phrase in ['never translation correctness','hardware equivalence','semantic equivalence','comparison against any model is outside scope']:
  if phrase not in b:pr.append('producer boundary insufficient');break
 base={'stream_schema_valid':not any('producer stream' in x or 'byte window' in x or 'object artifact closure' in x or x.startswith('instructions') or x in ('outside profile reasons not empty','byte window text fields invalid','isa profile text field invalid','symbol identity shape invalid','object artifact path unsafe','object artifact content-addressed path mismatch','object artifact path escapes artifact root','object artifact missing','object digest recomputation mismatch','pilot-2 object artifact reference missing') for x in pr),'instruction_count':len(ins) if isinstance(ins,list) else None,'byte_window_count':count,'outside_profile_reasons_empty':d.get('outside_profile_reasons')==[],'object_digest_pin':'pinned_not_recomputed_object_bytes_absent'}
 base.update(object_inv)
 return base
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
 closed=False
 if safe:
  refp=ec.pin_read_problems(repo,path)
  if refp:
   pr.extend('producer artifact closure: '+m for m in refp)
  else:
   closed=True
 exists=bool(closed and (repo/path).is_file())
 if pa.get('expected_schema')!='machine-tv-instruction-stream/v0':pr.append('expected producer schema mismatch')
 inv={'producer_artifact_present':exists,'producer_stream_state':pa.get('state')}
 if not exists:
  if pa.get('state')!='not_established' or 'absent' not in pa.get('reason',''):pr.append('absent producer artifact must be explicit not_established')
 else:
  if pa.get('state')!='interface_available':pr.append('present producer artifact state must be interface_available')
  h,n=sha(repo/path)
  if h!=pa.get('sha256') or n!=pa.get('byte_count'):pr.append('producer artifact digest or byte count mismatch')
  inv.update(validate_producer_stream(repo,path,pa,pr))
 b=d.get('boundary','')
 if 'never correctness' not in b or 'semantic equivalence' not in b or 'translation correctness' not in b:pr.append('boundary insufficient')
 return out(pr,inv)
def out(pr,inv=None):
 r={'schema':OUT,'outcome':'verified' if not pr else 'not_established','problems':pr,'boundary':'interface availability and byte-window reconstruction structure only; never correctness, translation correctness, hardware equivalence, semantic equivalence, defect absence, approval, or outcome-quality evidence'}
 if inv:r['inventory']=inv
 return r
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
