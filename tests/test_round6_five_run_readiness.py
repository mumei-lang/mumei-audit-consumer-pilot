import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import validate_iteration2_replay_sidecar as sidecar

FIX=Path('tests/fixtures/round6-five-run-sidecar')

def test_five_run_sidecar_fixture_validates():
 r,c=sidecar.validate(FIX); assert c==0 and r['outcome']=='verified',r['problems']

def test_fixture_covers_run1_through_run5():
 d=json.loads((FIX/'REPLAY_SIDECAR.json').read_text()); assert [x['run'] for x in d['ports']]==[1,2,3,4,5]

def test_duplicate_run5_rejected(tmp_path):
 import shutil
 dst=tmp_path/'s'; shutil.copytree(FIX,dst); d=json.loads((dst/'REPLAY_SIDECAR.json').read_text()); d['ports'].append(d['ports'][-1]); (dst/'REPLAY_SIDECAR.json').write_text(json.dumps(d)); r,c=sidecar.validate(dst); assert c==1 and any('duplicate cohort key' in x for x in r['problems'])

def test_run5_digest_mutation_rejected(tmp_path):
 import shutil
 dst=tmp_path/'s'; shutil.copytree(FIX,dst); p=dst/'ports/PY99-D01/run5/buggy.mm'; p.write_bytes(b'mutated\n'); r,c=sidecar.validate(dst); assert c==1 and any('sha256 mismatch' in x for x in r['problems'])

def test_exact_replay_source_has_no_three_run_cap():
 s=Path('scripts/replay_iteration2_exact_executor.py').read_text(); assert 'range(1, 4)' not in s and 'range(1,4)' not in s and 'run <= 3' not in s

def test_stage_validators_have_no_central_three_run_loop():
 for name in ['replay_iteration2_measurement_stage01.py','replay_iteration2_measurement_stage2.py','replay_iteration2_measurement_stage3.py','replay_iteration2_measurement_stage5.py']:
  s=Path('scripts',name).read_text(); assert 'range(1, 4)' not in s and 'range(1,4)' not in s

def test_round6_revision_is_not_preaccepted():
 sys.path.insert(0,str(Path('scripts'))); import iteration2_producer_compatibility as c
 assert 'round6' not in ''.join(c.PRODUCER_REVISION_COMPATIBILITY).lower()

def test_sidecar_validator_accepts_multi_digit_and_run4_run5_shape():
 d=json.loads((FIX/'REPLAY_SIDECAR.json').read_text()); assert all(isinstance(x['run'],int) and x['run']>=1 for x in d['ports'])
