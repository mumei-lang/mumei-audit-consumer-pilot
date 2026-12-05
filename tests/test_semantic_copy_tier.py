import hashlib,json
from pathlib import Path
from scripts.semantic_copy_tier import CANONICAL_INPUT_SCHEMA,CANONICAL_PROFILE,INPUT_SCHEMA,PRODUCER_TOKEN,alpha_canonicalize,canonical_tier,collapse_whitespace,normalize_text,shape_signature,tier,validate

def pin(root,name,data):
 p=root/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(data); return {'path':name,'sha256':hashlib.sha256(data).hexdigest(),'byte_count':len(data)}

def doc(rows): return {'schema':INPUT_SCHEMA,'rows':rows}
def row(root,name,c,b,e=None,tiername='other',prohibited=False,measured=True):
 return {'row_id':name,'candidate':pin(root,name+'-c',c),'baseline':pin(root,name+'-b',b),'exemplar':pin(root,name+'-e',e) if e is not None else None,'producer_tier':tiername,'direct_copy_prohibited':prohibited,'measured':measured}

def test_byte_identical_positive(tmp_path):
 r=row(tmp_path,'r',b'a==b',b'a==b',tiername='baseline-copy-byte-identical'); assert validate(doc([r]),tmp_path)['outcome']=='verified'

def test_normalized_only_positive(tmp_path):
 r=row(tmp_path,'r',b'a  ==  b',b'a==b',tiername='baseline-copy-normalized'); assert validate(doc([r]),tmp_path)['outcome']=='verified'

def test_exemplar_shaped_positive(tmp_path):
 r=row(tmp_path,'r',b'x==y+1',b'a==b',e=b'foo==bar+1',tiername='exemplar-copy-shaped'); assert validate(doc([r]),tmp_path)['outcome']=='verified'

def test_other_negative(tmp_path):
 r=row(tmp_path,'r',b'x==y+1',b'a==b',tiername='other'); assert validate(doc([r]),tmp_path)['outcome']=='verified'

def test_precedence_byte_beats_shape(tmp_path):
 assert tier(b'x==y',b'x==y',b'a==b')=='baseline-copy-byte-identical'

def test_precedence_normalized_beats_shape(tmp_path):
 assert tier(b'x  ==  y',b'x==y',b'a==b')=='baseline-copy-normalized'

def test_tier_mismatch_rejected(tmp_path):
 r=row(tmp_path,'r',b'a==b',b'a==b',tiername='other'); assert validate(doc([r]),tmp_path)['outcome']=='not_established'

def test_unknown_tier_rejected(tmp_path):
 r=row(tmp_path,'r',b'a',b'a',tiername='copy'); assert validate(doc([r]),tmp_path)['outcome']=='not_established'

def test_digest_mismatch_rejected(tmp_path):
 r=row(tmp_path,'r',b'a',b'a',tiername='baseline-copy-byte-identical'); r['candidate']['sha256']='0'*64; assert validate(doc([r]),tmp_path)['outcome']=='not_established'

def test_missing_exemplar_fails_closed(tmp_path):
 r=row(tmp_path,'r',b'x==y',b'a==b',e=b'q==z',tiername='exemplar-copy-shaped'); r['exemplar']['path']='missing'; assert validate(doc([r]),tmp_path)['outcome']=='not_established'

def test_direct_copy_prohibition_disjoint(tmp_path):
 r=row(tmp_path,'r',b'a',b'a',tiername=None,prohibited=True,measured=False); assert validate(doc([r]),tmp_path)['outcome']=='verified'
 r['measured']=True; assert validate(doc([r]),tmp_path)['outcome']=='not_established'

def test_run4_run5_identity_accepted(tmp_path):
 rows=[row(tmp_path,'X/run4',b'a',b'a',tiername='baseline-copy-byte-identical'),row(tmp_path,'X/run5',b'a',b'a',tiername='baseline-copy-byte-identical')]
 # distinct artifact paths collide intentionally corrected by unique names
 rows[0]['row_id']='X/run4'; rows[1]['row_id']='X/run5'; assert validate(doc(rows),tmp_path)['outcome']=='verified'

def test_normalization_boundary(tmp_path):
 assert normalize_text('a  ==\n\n b\r\n')=='a == b'
 assert tier(b'x+y',b'x + y',None)=='baseline-copy-normalized'

def test_identifier_shape_mismatch_negative(tmp_path):
 assert shape_signature('x==y+1')==shape_signature('foo==bar+1')
 assert shape_signature('x==y+1')!=shape_signature('foo==bar+2')

def test_exact_keys_rejected(tmp_path):
 d=doc([]); d['extra']=1; assert validate(d,tmp_path)['outcome']=='not_established'

def test_duplicate_row_rejected(tmp_path):
 a=row(tmp_path,'r',b'a',b'a',tiername='baseline-copy-byte-identical'); b=dict(a); assert validate(doc([a,b]),tmp_path)['outcome']=='not_established'

def test_unmeasured_nonprohibited_rejected(tmp_path):
 r=row(tmp_path,'r',b'a',b'a',tiername='baseline-copy-byte-identical',measured=False); assert validate(doc([r]),tmp_path)['outcome']=='not_established'

def test_whitespace_normalization_does_not_merge_identifier_tokens():
    assert tier(b'a b',b'ab',None)=='other'

def test_absolute_artifact_path_rejected(tmp_path):
    outside=tmp_path/'outside'; outside.write_bytes(b'x')
    r={'row_id':'r','candidate':{'path':str(outside),'sha256':'0'*64,'byte_count':1},'baseline':pin(tmp_path,'base',b'x'),'exemplar':None,'producer_tier':'baseline-copy-byte-identical','direct_copy_prohibited':False,'measured':True}
    assert validate(doc([r]),tmp_path)['outcome']=='not_established'

def test_non_boolean_flags_rejected(tmp_path):
    r=row(tmp_path,'r',b'x',b'x'); r['direct_copy_prohibited']='false'
    assert validate(doc([r]),tmp_path)['outcome']=='not_established'

def test_non_utf8_byte_identical_positive():
    assert tier(b'\xff\x00',b'\xff\x00',None)=='baseline-copy-byte-identical'

def test_non_utf8_nonidentical_other():
    assert tier(b'\xff\x00',b'\xff\x01',None)=='other'




def cdoc(rows,profile=CANONICAL_PROFILE):
    return {'schema':CANONICAL_INPUT_SCHEMA,'profile':profile,'rows':rows}

def crow(root,name,c,b,tiername='other',prohibited=False,measured=True):
    return {'row_id':name,'candidate':pin(root,name+'-canonical-c',c),'baseline':pin(root,name+'-canonical-b',b),'producer_tier':tiername,'direct_copy_prohibited':prohibited,'measured':measured}

def test_canonical_byte_identical_positive(tmp_path):
    r=crow(tmp_path,'cr',b'x >= 0',b'x >= 0',tiername='byte-identical')
    out=validate(cdoc([r]),tmp_path); assert out['outcome']=='verified' and out['profile']==CANONICAL_PROFILE

def test_canonical_whitespace_removed_not_folded():
    assert collapse_whitespace('a  ==\n b')=='a==b'
    assert canonical_tier(b'a b',b'ab')=='whitespace-normalized'

def test_canonical_alpha_renamed_baseline_copy():
    assert canonical_tier(b'x <= y and x >= 0',b'a <= b and a >= 0')=='alpha-renamed-semantic-copy'

def test_canonical_precedence_byte_identical_first():
    assert canonical_tier(b'x==y',b'x==y')=='byte-identical'

def test_canonical_precedence_whitespace_before_alpha():
    assert canonical_tier(b'x  ==  y',b'x==y')=='whitespace-normalized'

def test_canonical_numeric_literal_difference_other():
    assert canonical_tier(b'x >= 1',b'x >= 0')=='other'

def test_canonical_keyword_difference_other():
    assert canonical_tier(b'x >= 0 or x <= y',b'x >= 0 and x <= y')=='other'

def test_canonical_keywords_not_alpha_renamed():
    assert alpha_canonicalize('forall x exists y and true')=='forallv0existsv1andtrue'

def test_canonical_result_identifier_is_renamed():
    assert alpha_canonicalize('result >= 0')=='v0>=0'

def test_canonical_member_access_components_renamed_independently():
    assert alpha_canonicalize('result.total >= 0')=='v0.v1>=0'

def test_canonical_inconsistent_renaming_fails():
    assert canonical_tier(b'x <= x',b'a <= b')=='other'

def test_canonical_first_occurrence_order_is_deterministic():
    assert alpha_canonicalize('z + a + z')=='v0+v1+v0'

def test_canonical_symbol_runs_are_structural():
    assert alpha_canonicalize('x>=0')=='v0>=0'
    assert PRODUCER_TOKEN.findall('x>=0')==['x','>=','0']
    assert PRODUCER_TOKEN.findall('x> =0')==['x','>',' ','=','0']

def test_canonical_symbol_run_shape_difference_other():
    assert canonical_tier(b'x >= 0',b'x > 0')=='other'

def test_canonical_input_rejects_exemplar_key(tmp_path):
    r=crow(tmp_path,'cr',b'x',b'x',tiername='byte-identical'); r['exemplar']=None
    assert validate(cdoc([r]),tmp_path)['outcome']=='not_established'

def test_canonical_legacy_tier_label_rejected(tmp_path):
    r=crow(tmp_path,'cr',b'x',b'x',tiername='baseline-copy-byte-identical')
    assert validate(cdoc([r]),tmp_path)['outcome']=='not_established'

def test_canonical_mismatch_rejected(tmp_path):
    r=crow(tmp_path,'cr',b'a b',b'ab',tiername='other')
    assert validate(cdoc([r]),tmp_path)['outcome']=='not_established'

def test_canonical_prohibited_row_disjoint(tmp_path):
    r=crow(tmp_path,'cr',b'a',b'a',tiername=None,prohibited=True,measured=False)
    assert validate(cdoc([r]),tmp_path)['outcome']=='verified'
    r['measured']=True
    assert validate(cdoc([r]),tmp_path)['outcome']=='not_established'

def test_canonical_missing_baseline_fails_closed(tmp_path):
    r=crow(tmp_path,'cr',b'a',b'a',tiername='byte-identical'); r['baseline']['path']='missing'
    out=validate(cdoc([r]),tmp_path); assert out['outcome']=='not_established'

def test_canonical_profile_mismatch_rejected(tmp_path):
    r=crow(tmp_path,'cr',b'a',b'a',tiername='byte-identical')
    assert validate(cdoc([r],profile='wrong'),tmp_path)['outcome']=='not_established'

def test_canonical_duplicate_row_rejected(tmp_path):
    a=crow(tmp_path,'cr',b'a',b'a',tiername='byte-identical'); b=dict(a)
    assert validate(cdoc([a,b]),tmp_path)['outcome']=='not_established'

def test_canonical_non_utf8_byte_identical_positive():
    assert canonical_tier(b'\xff\x00',b'\xff\x00')=='byte-identical'

def test_canonical_non_utf8_nonidentical_other():
    assert canonical_tier(b'\xff\x00',b'\xff\x01')=='other'

def test_legacy_profile_still_uses_exemplar_shape():
    assert tier(b'x==y+1',b'a==b',b'foo==bar+1')=='exemplar-copy-shaped'
    assert canonical_tier(b'x==y',b'a==b')=='alpha-renamed-semantic-copy'
