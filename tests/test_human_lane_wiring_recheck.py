import json,sys
from pathlib import Path
sys.path.insert(0,'scripts')
import validate_human_lane_wiring_recheck as v
A=Path('metrics/human-lane-wiring-recheck/v0.json')
def test_verified():
 r=v.validate(Path('.'),A);assert r['outcome']=='verified' and not r['problems']
def test_scope_and_probe():
 d=json.loads(A.read_text());assert d['change_scope']['exact_test_and_doc_only'] is True;assert d['change_scope']['json_sarif_gate_files_changed']==[];assert d['direct_probe']['exit_code']==0 and d['direct_probe']['one_passed'] is True and d['direct_probe']['command_exact'] is True;assert d['wiring_evidence']['test_git_blob_match'] is True and d['wiring_evidence']['doc_git_blob_match'] is True
def test_patch_digest_pin():
 d=json.loads(A.read_text());assert d['patch']['sha256']=='2a68e1bc2d5c7bf24a13f23d5060be438056fcf455d16cd04bc5747829081444';assert d['patch']['byte_count']==3382;assert d['patch']['git_blob_sha']=='c51cc195b0d0eab1b20c2d911a5fbb1c15a3b320'
def test_mutation():
 d=json.loads(A.read_text());d['direct_probe']['exit_code']=1;p=Path('/tmp/hlwmut.json');p.write_text(json.dumps(d));assert v.validate(Path('.'),p)['outcome']=='not_established'
def test_invalid():
 p=Path('/tmp/hlwbad.json');p.write_text('{');assert v.validate(Path('.'),p)['outcome']=='not_established'
def test_lane_registered():
 t=Path('.github/workflows/consumer-semantics.yml').read_text();assert 'test_human_lane_wiring_recheck.py' in t and 'scripts/validate_human_lane_wiring_recheck.py' in t and 'evidence/human-lane-wiring-recheck/**' in t
def test_boundary():
 d=json.loads(A.read_text());assert 'no correctness' in d['producer_claim_assessment']['boundary'] and 'environmental direct probe' in d['producer_claim_assessment']['independent_probe']
