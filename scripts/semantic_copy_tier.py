#!/usr/bin/env python3
"""Consumer-owned syntactic copy-tier validation machinery."""
import argparse,hashlib,json,re,sys
from pathlib import Path

INPUT_SCHEMA='mumei-audit-consumer-pilot.semantic-copy-input/v0'
RESULT_SCHEMA='mumei-audit-consumer-pilot.semantic-copy-validation/v0'
TIERS=['baseline-copy-byte-identical','baseline-copy-normalized','exemplar-copy-shaped','other']
ROW_KEYS={'row_id','candidate','baseline','exemplar','producer_tier','direct_copy_prohibited','measured'}
ART_KEYS={'path','sha256','byte_count'}
TOKEN=re.compile(r'[A-Za-z_][A-Za-z0-9_]*|\d+|==|!=|<=|>=|&&|\|\||[^\sA-Za-z0-9_]')
IDENT=re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')

def sha(p): b=p.read_bytes(); return hashlib.sha256(b).hexdigest(),len(b)
def normalize_text(text):
    # Consumer-owned v0 syntactic normalization: strip trailing whitespace, remove all whitespace characters. This is not parsing or semantics.
    return ''.join(text.split())

def shape_signature(text):
    tokens=TOKEN.findall(normalize_text(text))
    out=[]; mapping={}; n=0
    for tok in tokens:
        if IDENT.match(tok):
            if tok not in mapping:
                n+=1; mapping[tok]=f'${n}'
            out.append(mapping[tok])
        else: out.append(tok)
    return tuple(out)

def tier(candidate:bytes,baseline:bytes,exemplar:bytes|None=None):
    try: ct=candidate.decode(); bt=baseline.decode(); et=exemplar.decode() if exemplar is not None else None
    except UnicodeDecodeError: return 'other'
    if candidate==baseline: return 'baseline-copy-byte-identical'
    if normalize_text(ct)==normalize_text(bt): return 'baseline-copy-normalized'
    if et is not None and shape_signature(ct)==shape_signature(et): return 'exemplar-copy-shaped'
    return 'other'

def exact(obj,keys,label,problems):
    if not isinstance(obj,dict) or set(obj)!=keys: problems.append(f'{label}: exact keys violation'); return False
    return True

def read_pin(root,spec,label,problems):
    if not exact(spec,ART_KEYS,label,problems): return None
    rel=spec['path']; p=(root/rel).resolve()
    if '..' in Path(rel).parts or not p.is_file(): problems.append(f'{label}: missing or unsafe path'); return None
    h,n=sha(p)
    if h!=spec['sha256'] or n!=spec['byte_count']: problems.append(f'{label}: digest or byte count mismatch'); return None
    return p.read_bytes()

def validate(doc,root=Path('.')):
    problems=[]; rows_out=[]
    if not isinstance(doc,dict) or set(doc)!={'schema','rows'}: problems.append('root: exact keys violation')
    else:
        if doc['schema']!=INPUT_SCHEMA: problems.append('schema mismatch')
        if not isinstance(doc.get('rows'),list) or not doc['rows']: problems.append('rows: non-empty list required')
        else:
            seen=set()
            for i,row in enumerate(doc['rows']):
                label=f'rows[{i}]'
                if not exact(row,ROW_KEYS,label,problems): continue
                rid=row['row_id']
                if not isinstance(rid,str) or not rid or rid in seen: problems.append(f'{label}: bad or duplicate row_id')
                seen.add(rid)
                cb=read_pin(root,row['candidate'],label+'.candidate',problems)
                bb=read_pin(root,row['baseline'],label+'.baseline',problems)
                eb=None
                if row['exemplar'] is not None: eb=read_pin(root,row['exemplar'],label+'.exemplar',problems)
                if row['direct_copy_prohibited'] is True:
                    if row['measured'] is not False or row['producer_tier'] is not None: problems.append(f'{label}: prohibited row must be unmeasured and tierless')
                    rows_out.append({'row_id':rid,'computed_tier':None,'tier_match':None,'excluded_reason':'direct_copy_prohibited'})
                    continue
                if row['measured'] is not True: problems.append(f'{label}: non-prohibited row must be measured')
                if row['producer_tier'] not in TIERS: problems.append(f'{label}: unknown producer tier'); continue
                if cb is None or bb is None: continue
                got=tier(cb,bb,eb)
                match=got==row['producer_tier']
                if not match: problems.append(f'{label}: tier mismatch computed={got}')
                rows_out.append({'row_id':rid,'computed_tier':got,'tier_match':match,'excluded_reason':None})
    return {'schema':RESULT_SCHEMA,'outcome':'verified' if not problems else 'not_established','problems':problems,'rows':rows_out,'boundary':'syntactic copy-tier transcription only; never copy intent, correctness, adequacy, approval, detection, resolution, separation, or semantic equivalence'}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('input',type=Path); a=ap.parse_args(); r=validate(json.loads(a.input.read_text()),a.input.parent); print(json.dumps(r,sort_keys=True)); return 0 if r['outcome']=='verified' else 1
if __name__=='__main__': sys.exit(main())
