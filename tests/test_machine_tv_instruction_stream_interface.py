import json
from pathlib import Path
from scripts.validate_machine_tv_instruction_stream_interface import validate
R=Path(__file__).resolve().parents[1];M=R/'evidence/machine-tv-instruction-stream-interface/v0.json';P=R/'evidence/machine-tv/producer-instruction-stream.json'
def test_committed():
 x=validate(R,M);assert x['outcome']=='verified',x
 assert x['inventory']['producer_artifact_present'] is True
 assert x['inventory']['producer_stream_state']=='interface_available'
 assert x['inventory']['stream_schema_valid'] is True
 assert x['inventory']['instruction_count']==2 and x['inventory']['byte_window_count']==5
 assert x['inventory']['outside_profile_reasons_empty'] is True
 assert x['inventory']['object_digest_pin']=='recomputed_from_vendored_object_bytes'
 assert x['inventory']['object_artifact_present'] is True and x['inventory']['object_byte_count']==752
def var(tmp_path,fn):
 d=json.loads(M.read_text());fn(d);p=tmp_path/'m.json';p.write_text(json.dumps(d));return validate(R,p)
def test_exact_keys(tmp_path):assert var(tmp_path,lambda d:d.update(extra=1))['outcome']=='not_established'
def test_state_mutation(tmp_path):assert var(tmp_path,lambda d:d['producer_artifact'].update(state='established'))['outcome']=='not_established'
def test_outcome_vocabulary(tmp_path):assert var(tmp_path,lambda d:d['interface_contract'].update(closed_comparison_outcomes=['agree']))['outcome']=='not_established'
def test_execution_boundary(tmp_path):assert var(tmp_path,lambda d:d['interface_contract'].update(producer_code_execution='allowed'))['outcome']=='not_established'
def test_boundary(tmp_path):assert var(tmp_path,lambda d:d.update(boundary='x'))['outcome']=='not_established'
def test_digest_mutation(tmp_path):assert var(tmp_path,lambda d:d['producer_artifact'].update(sha256='0'*64))['outcome']=='not_established'
def prodvar(tmp_path,fn):
 d=json.loads(P.read_text());fn(d)
 root=tmp_path/'root';(root/'evidence/machine-tv').mkdir(parents=True);(root/'evidence/machine-tv/producer-instruction-stream.json').write_text(json.dumps(d))
 return validate(root,M)
def test_stream_schema_mutation(tmp_path):assert prodvar(tmp_path,lambda d:d.update(schema='x'))['outcome']=='not_established'
def test_byte_window_reconstruction_mutation(tmp_path):assert prodvar(tmp_path,lambda d:d['byte_window'].update(byte_count=6))['outcome']=='not_established'
def test_instruction_hex_mutation(tmp_path):assert prodvar(tmp_path,lambda d:d['instructions'][0].update(bytes_hex='00'))['outcome']=='not_established'
def test_noncontiguous_offset_mutation(tmp_path):assert prodvar(tmp_path,lambda d:d['instructions'][1].update(offset=5))['outcome']=='not_established'
def test_outside_profile_mutation(tmp_path):assert prodvar(tmp_path,lambda d:d.update(outside_profile_reasons=['x']))['outcome']=='not_established'
def test_producer_boundary_mutation(tmp_path):assert prodvar(tmp_path,lambda d:d.update(boundary='x'))['outcome']=='not_established'
def test_object_digest_pin_mutation(tmp_path):assert prodvar(tmp_path,lambda d:d.update(object_digest='0'*64))['outcome']=='not_established'
def test_isa_profile_mutation(tmp_path):assert prodvar(tmp_path,lambda d:d.update(isa_profile=''))['outcome']=='not_established'
def test_symbol_identity_shape_mutation(tmp_path):assert prodvar(tmp_path,lambda d:d.update(symbol_identity={'function':'pilot_add'}))['outcome']=='not_established'
def test_byte_window_text_mutation(tmp_path):assert prodvar(tmp_path,lambda d:d['byte_window'].update(encoding=''))['outcome']=='not_established'
def test_object_bytes_mutation(tmp_path):
 root=tmp_path/'root';(root/'evidence/machine-tv/objects').mkdir(parents=True)
 d=json.loads(P.read_text());(root/'evidence/machine-tv/producer-instruction-stream.json').write_text(json.dumps(d))
 (root/'evidence/machine-tv/objects/f76c3bc3c2981ba7610ffb440e94f8a17b23a386f3e28bd955a9469afe2efb59.o').write_bytes(b'bad')
 assert validate(root,M)['outcome']=='not_established'
def test_object_reference_mutation(tmp_path):assert prodvar(tmp_path,lambda d:d['symbol_identity'].update(object_artifact='objects/missing.o'))['outcome']=='not_established'
def test_pilot2_object_reference_missing(tmp_path):assert prodvar(tmp_path,lambda d:d['symbol_identity'].pop('object_artifact'))['outcome']=='not_established'
def test_committed_validation_artifact_current():
 v=json.loads((R/'evidence/machine-tv-instruction-stream-interface/v0-validation.json').read_text());assert v==validate(R,M)

def specimen(slug):
 return R/f'evidence/machine-tv-instruction-stream-interface/v0-{slug}.json'
def test_mul_specimen_committed():
 x=validate(R,specimen('mul'));assert x['outcome']=='verified',x
 assert x['inventory']['instruction_count']==3 and x['inventory']['byte_window_count']==8 and x['inventory']['object_byte_count']==752
 assert x['inventory']['object_digest_pin']=='recomputed_from_vendored_object_bytes'
def test_max_specimen_committed():
 x=validate(R,specimen('max'));assert x['outcome']=='verified',x
 assert x['inventory']['instruction_count']==6 and x['inventory']['byte_window_count']==13 and x['inventory']['object_byte_count']==760
 assert x['inventory']['object_digest_pin']=='recomputed_from_vendored_object_bytes'
def test_canonical_producer_digest_unchanged():
 d=json.loads(P.read_text());assert d['version']=='pilot-2' and d['object_digest']=='f76c3bc3c2981ba7610ffb440e94f8a17b23a386f3e28bd955a9469afe2efb59'
def test_max_validation_artifact_current():
 m=specimen('max');v=json.loads((R/'evidence/machine-tv-instruction-stream-interface/v0-max-validation.json').read_text());assert v==validate(R,m)
def test_mul_validation_artifact_current():
 m=specimen('mul');v=json.loads((R/'evidence/machine-tv-instruction-stream-interface/v0-mul-validation.json').read_text());assert v==validate(R,m)


def test_load_specimen_committed():
 x=validate(R,specimen('load'));assert x['outcome']=='verified',x
 assert x['inventory']['instruction_count']==8 and x['inventory']['byte_window_count']==17 and x['inventory']['object_byte_count']==776
 assert x['inventory']['object_digest_pin']=='recomputed_from_vendored_object_bytes'
def test_load_validation_artifact_current():
 m=specimen('load');v=json.loads((R/'evidence/machine-tv-instruction-stream-interface/v0-load-validation.json').read_text());assert v==validate(R,m)
