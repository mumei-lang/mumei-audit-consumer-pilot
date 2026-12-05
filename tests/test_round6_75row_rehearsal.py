import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import rehearse_round6_75rows as r
import validate_iteration2_replay_sidecar as sidecar
import semantic_copy_tier as semantic
ROOT=Path('evidence/round6-75row-rehearsal')

def test_sidecar_75_rows_verified():
 out,c=sidecar.validate(ROOT/'sidecar');assert c==0 and out['outcome']=='verified'
 d=json.loads((ROOT/'sidecar/REPLAY_SIDECAR.json').read_text());assert len(d['ports'])==75 and len({(x['id'],x['run']) for x in d['ports']})==75

def test_semantic_copy_75_rows_verified():
 inp=json.loads((ROOT/'semantic-copy/semantic-copy-input.json').read_text());out=semantic.validate(inp,ROOT/'semantic-copy');assert out['outcome']=='verified' and len(out['rows'])==75

def test_rehearsal_report_shape_and_gaps():
 out=r.rehearse();assert out['synthetic_rows']==75 and out['outcome']=='partial_rehearsal_gaps_present';assert len(out['gaps'])==5

def test_rehearsal_sidecar_and_semantic_checks_verified():
 out=r.rehearse();by={x['name']:x for x in out['checks']};assert by['replay-sidecar closure and 75-key shape']['outcome']=='verified';assert by['semantic-copy input validation']['outcome']=='verified'

def test_full_bundle_chain_gaps_are_honest():
 out=r.rehearse();text=json.dumps(out);assert 'no complete 75-row synthetic iteration-2 bundle exists' in text;assert 'not_established' in text

def test_no_central_three_run_cap():
 out=r.rehearse();by={x['name']:x for x in out['checks']};assert by['central three-run cap source audit']['outcome']=='verified'

def test_mutating_run5_port_digest_fails_closed(tmp_path):
 import shutil
 dst=tmp_path/'s';shutil.copytree(ROOT/'sidecar',dst);p=dst/'ports/SYN01-D01/run5/buggy.mm';p.write_bytes(b'mutated')
 out,c=sidecar.validate(dst);assert c==1 and any('sha256 mismatch' in x for x in out['problems'])

def test_fixture_is_explicitly_synthetic_and_bounded():
 text=(ROOT/'rehearsal-report.json').read_text();assert 'synthetic structural rehearsal only' in text and 'round-6 readiness' in text
