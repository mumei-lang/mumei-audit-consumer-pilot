#!/usr/bin/env python3
"""Consumer-owned syntactic copy-tier validation machinery."""
import argparse,hashlib,json,re,sys
from pathlib import Path

INPUT_SCHEMA='mumei-audit-consumer-pilot.semantic-copy-input/v0'
RESULT_SCHEMA='mumei-audit-consumer-pilot.semantic-copy-validation/v0'
CANONICAL_INPUT_SCHEMA='mumei-audit-consumer-pilot.semantic-copy-input/v1'
CANONICAL_RESULT_SCHEMA='mumei-audit-consumer-pilot.semantic-copy-canonical-validation/v0'
CANONICAL_PROFILE='producer-canonical-semantic-copy/v0'
TIERS=['baseline-copy-byte-identical','baseline-copy-normalized','exemplar-copy-shaped','other']
CANONICAL_TIERS=['byte-identical','whitespace-normalized','alpha-renamed-semantic-copy','other']
ROW_KEYS={'row_id','candidate','baseline','exemplar','producer_tier','direct_copy_prohibited','measured'}
CANONICAL_ROW_KEYS={'row_id','candidate','baseline','producer_tier','direct_copy_prohibited','measured'}
ART_KEYS={'path','sha256','byte_count'}
TOKEN=re.compile(r'[A-Za-z_][A-Za-z0-9_]*|\d+|==|!=|<=|>=|&&|\|\||[^\sA-Za-z0-9_]')
IDENT=re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')
PRODUCER_TOKEN=re.compile(r'[A-Za-z_][A-Za-z0-9_]*|\d+|[^A-Za-z0-9_\s]+|\s+')
KEYWORDS=frozenset({'and','or','not','implies','true','false','forall','exists','if','then','else','let','in'})
BOUNDARY='syntactic copy-tier transcription only; never copy intent, correctness, adequacy, approval, detection, resolution, separation, or semantic equivalence'


def sha(p): b=p.read_bytes(); return hashlib.sha256(b).hexdigest(),len(b)
def strict_json(data):
    def pairs(xs):
        out={}
        for k,v in xs:
            if k in out: raise ValueError('duplicate key '+k)
            out[k]=v
        return out
    return json.loads(data,object_pairs_hook=pairs,parse_constant=lambda x: (_ for _ in ()).throw(ValueError('non-finite '+x)))

def normalize_text(text):
    # Legacy consumer-owned v0 syntactic normalization: canonicalize the token
    # stream so whitespace layout is ignored without merging distinct adjacent identifiers.
    return ' '.join(TOKEN.findall(text))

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
    if candidate==baseline: return 'baseline-copy-byte-identical'
    try: ct=candidate.decode(); bt=baseline.decode(); et=exemplar.decode() if exemplar is not None else None
    except UnicodeDecodeError: return 'other'
    if normalize_text(ct)==normalize_text(bt): return 'baseline-copy-normalized'
    if et is not None and shape_signature(ct)==shape_signature(et): return 'exemplar-copy-shaped'
    return 'other'

def collapse_whitespace(text):
    return re.sub(r'\s+','',text)

def alpha_canonicalize(text):
    mapping={}; out=[]
    for token in PRODUCER_TOKEN.findall(text):
        if token.isspace(): continue
        if IDENT.fullmatch(token) and token not in KEYWORDS:
            if token not in mapping: mapping[token]=f'v{len(mapping)}'
            out.append(mapping[token])
        else: out.append(token)
    return ''.join(out)

def canonical_tier(candidate:bytes,baseline:bytes):
    if candidate==baseline: return 'byte-identical'
    try: ct=candidate.decode(); bt=baseline.decode()
    except UnicodeDecodeError: return 'other'
    if collapse_whitespace(ct)==collapse_whitespace(bt): return 'whitespace-normalized'
    if alpha_canonicalize(ct)==alpha_canonicalize(bt): return 'alpha-renamed-semantic-copy'
    return 'other'

def exact(obj,keys,label,problems):
    if not isinstance(obj,dict) or set(obj)!=keys: problems.append(f'{label}: exact keys violation'); return False
    return True

def read_pin(root,spec,label,problems):
    if not exact(spec,ART_KEYS,label,problems): return None
    rel=spec['path']
    if not isinstance(rel,str) or not rel or Path(rel).is_absolute() or '..' in Path(rel).parts:
        problems.append(f'{label}: missing or unsafe path'); return None
    p=(root/rel).resolve(); base=root.resolve()
    try: p.relative_to(base)
    except ValueError: problems.append(f'{label}: path escapes root'); return None
    if not p.is_file(): problems.append(f'{label}: missing or unsafe path'); return None
    h,n=sha(p)
    if h!=spec['sha256'] or n!=spec['byte_count']: problems.append(f'{label}: digest or byte count mismatch'); return None
    return p.read_bytes()

def validate_row_state(row,label,problems):
    if not isinstance(row['direct_copy_prohibited'],bool) or not isinstance(row['measured'],bool):
        problems.append(f'{label}: boolean flags required'); return 'invalid'
    if row['direct_copy_prohibited'] is True:
        if row['measured'] is not False or row['producer_tier'] is not None:
            problems.append(f'{label}: prohibited row must be unmeasured and tierless')
            return 'invalid'
        return 'excluded'
    if row['measured'] is not True: problems.append(f'{label}: non-prohibited row must be measured')
    return 'measured'

def validate_legacy(doc,root=Path('.')):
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
                if not isinstance(row['direct_copy_prohibited'],bool) or not isinstance(row['measured'],bool): problems.append(f'{label}: boolean flags required'); continue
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
    return {'schema':RESULT_SCHEMA,'outcome':'verified' if not problems else 'not_established','problems':problems,'rows':rows_out,'boundary':BOUNDARY}

def validate_canonical(doc,root=Path('.')):
    problems=[]; rows_out=[]
    required={'schema','profile','rows'}
    if not isinstance(doc,dict) or set(doc)!=required: problems.append('root: exact keys violation')
    else:
        if doc['schema']!=CANONICAL_INPUT_SCHEMA: problems.append('schema mismatch')
        if doc['profile']!=CANONICAL_PROFILE: problems.append('compatibility profile mismatch')
        if not isinstance(doc.get('rows'),list) or not doc['rows']: problems.append('rows: non-empty list required')
        else:
            seen=set()
            for i,row in enumerate(doc['rows']):
                label=f'rows[{i}]'
                if not exact(row,CANONICAL_ROW_KEYS,label,problems): continue
                rid=row['row_id']
                if not isinstance(rid,str) or not rid or rid in seen: problems.append(f'{label}: bad or duplicate row_id')
                seen.add(rid)
                cb=read_pin(root,row['candidate'],label+'.candidate',problems)
                bb=read_pin(root,row['baseline'],label+'.baseline',problems)
                state=validate_row_state(row,label,problems)
                if state=='invalid': continue
                if state=='excluded':
                    rows_out.append({'row_id':rid,'computed_tier':None,'tier_match':None,'excluded_reason':'direct_copy_prohibited'})
                    continue
                if row['producer_tier'] not in CANONICAL_TIERS: problems.append(f'{label}: unknown producer tier'); continue
                if cb is None or bb is None: continue
                got=canonical_tier(cb,bb)
                match=got==row['producer_tier']
                if not match: problems.append(f'{label}: tier mismatch computed={got}')
                rows_out.append({'row_id':rid,'computed_tier':got,'tier_match':match,'excluded_reason':None})
    return {'schema':CANONICAL_RESULT_SCHEMA,'profile':CANONICAL_PROFILE,'outcome':'verified' if not problems else 'not_established','problems':problems,'rows':rows_out,'boundary':BOUNDARY+'; candidate-baseline 3-tier profile only, candidate-exemplar M5 measurement is separate'}

def validate(doc,root=Path('.')):
    if isinstance(doc,dict) and doc.get('schema')==CANONICAL_INPUT_SCHEMA: return validate_canonical(doc,root)
    return validate_legacy(doc,root)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('input',type=Path); a=ap.parse_args(); r=validate(strict_json(a.input.read_text()),a.input.parent); print(json.dumps(r,sort_keys=True)); return 0 if r['outcome']=='verified' else 1
if __name__=='__main__': sys.exit(main())
