import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import validate_evidence_menu_checklist as v


def write(root,mut=None,valid_pin=True):
 b=root/'bundle'; b.mkdir(parents=True); (b/'PINNED_SOURCE.json').write_text('{}')
 d=hashlib.sha256((b/'PINNED_SOURCE.json').read_bytes()).hexdigest() if valid_pin else '0'*64
 x={'schema':v.SCHEMA,'subject':{'bundle_path':'bundle','bundle_pin_sha256':d,'plan_digest':'1'*64},'checks':[{'id':'digest','evidence_class':'digest_integrity','status':'verified','evidence_reference':'x','notes':''}],'boundary':v.BOUNDARY}
 if mut: mut(x)
 (root/'EVIDENCE_MENU_CHECKLIST.json').write_text(json.dumps(x,sort_keys=True))
def ok(tmp_path): write(tmp_path); _r,_c=v.validate(tmp_path); assert c==0 and r['outcome']=='verified',r['problems']
def test_valid(tmp_path): ok(tmp_path)
def test_missing(tmp_path):
    _r, c = v.validate(tmp_path)
    assert c == 1
def test_pin_mismatch(tmp_path): write(tmp_path, valid_pin=False)
    r, _c = v.validate(tmp_path)
    assert 'subject.bundle_pin_sha256: mismatch' in r['problems']
def test_unknown_class(tmp_path): write(tmp_path,lambda x:x['checks'][0].update(evidence_class='semantic_correctness'))
    r, _c = v.validate(tmp_path)
    assert 'checks[0].evidence_class: unknown' in r['problems']
def test_unknown_status(tmp_path): write(tmp_path,lambda x:x['checks'][0].update(status='approved'))
    r, _c = v.validate(tmp_path)
    assert 'checks[0].status: unknown' in r['problems']
def test_duplicate_id(tmp_path): write(tmp_path,lambda x:x['checks'].append(dict(x['checks'][0])))
    r, _c = v.validate(tmp_path)
    assert 'checks[1].id: duplicate' in r['problems']
def test_boundary_mutation(tmp_path): write(tmp_path,lambda x:x.update(boundary='x'))
    r, _c = v.validate(tmp_path)
    assert 'checklist.boundary: exact mismatch' in r['problems']
def test_escape_subject(tmp_path): write(tmp_path,lambda x:x['subject'].update(bundle_path='../outside'))
    r, _c = v.validate(tmp_path)
    assert c==1
