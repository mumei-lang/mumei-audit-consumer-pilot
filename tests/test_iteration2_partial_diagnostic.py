import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import reconstruct_iteration2_partial_diagnostic as r


def test_round1_partial_diagnostic_manifest():
 p=Path('evidence/iteration2-real-bundles/round1/consumer_verification/compatibility-reconstructed-sidecar/partial-diagnostic-manifest.json')
 d=json.loads(p.read_text())
 assert d['schema']==r.SCHEMA and d['reconstruction_class']=='compatibility_reconstructed'
 assert d['original_exact_replay'] is False and d['execution_performed'] is False
 assert (d['port_rows_digest_verified'],d['port_rows_total'])==(26,26)
 assert d['runtime_closure']['executor_bytes']['status']=='not_included'
 assert d['runtime_closure']['z3_runtime_bytes']['status']=='not_included'
 assert d['runtime_closure']['vacuity_witness_raw_values']['status']=='not_included'
 assert not d['missing_source_bytes'] and not d['digest_mismatches']


def test_round2_partial_diagnostic_manifest():
 p=Path('evidence/iteration2-real-bundles/round2/consumer_verification/compatibility-reconstructed-sidecar/partial-diagnostic-manifest.json')
 d=json.loads(p.read_text())
 assert (d['port_rows_digest_verified'],d['port_rows_total'])==(29,29)
 assert d['runtime_closure']['executor_bytes']['historical_pin'] is None
 assert d['outcome']=='compatibility_reconstructed'


def test_round1_reconstructed_bytes_match_inventory():
 root=Path('evidence/iteration2-real-bundles/round1/consumer_verification/compatibility-reconstructed-sidecar')
 d=json.loads((root/'partial-diagnostic-manifest.json').read_text())
 assert d['file_inventory']
 for f in d['file_inventory']:
  b=(root/f['path']).read_bytes()
  assert r.sha(b)==f['sha256'] and len(b)==f['byte_count']


def make_fixture(tmp_path,port_text=b'atom x() { }'):
 rr=tmp_path/'round';pr=tmp_path/'producer';out=tmp_path/'out'
 digest=r.sha(port_text)
 src=pr/'proofs/x/X';src.mkdir(parents=True);(src/'buggy.mm').write_bytes(port_text);(src/'fixed.mm').write_bytes(port_text)
 (rr/'artifacts').mkdir(parents=True)
 pins={'ports':{'X/run1':{'port_path':'proofs/x/X','buggy_mm_sha256':digest,'fixed_mm_sha256':digest}},'mumei_binary':None}
 (rr/'artifacts/baseline_iteration1.json').write_text(json.dumps({'pins':pins}))
 return rr,pr,out


def test_synthetic_reconstruction_success(tmp_path):
 rr,pr,out=make_fixture(tmp_path)
 d=r.reconstruct(rr,pr,out)
 assert d['outcome']=='compatibility_reconstructed' and d['port_rows_digest_verified']==1
 assert (out/'ports/X/buggy.mm').is_file()


def test_digest_mismatch_fails_closed(tmp_path):
 rr,pr,out=make_fixture(tmp_path)
 (pr/'proofs/x/X/buggy.mm').write_bytes(b'changed')
 d=r.reconstruct(rr,pr,out)
 assert d['outcome']=='not_established' and d['digest_mismatches']==['X/run1/buggy']


def test_missing_port_source_fails_closed(tmp_path):
 rr,pr,out=make_fixture(tmp_path)
 (pr/'proofs/x/X/fixed.mm').unlink()
 d=r.reconstruct(rr,pr,out)
 assert d['outcome']=='not_established' and d['missing_source_bytes']==['X/run1/fixed']


def test_bad_port_path_rejected(tmp_path):
 rr,pr,out=make_fixture(tmp_path)
 x=json.loads((rr/'artifacts/baseline_iteration1.json').read_text());x['pins']['ports']['X/run1']['port_path']='../outside'
 (rr/'artifacts/baseline_iteration1.json').write_text(json.dumps(x))
 with pytest.raises(ValueError,match='bad port path'):r.reconstruct(rr,pr,out)
